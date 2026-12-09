"""Tela Estudos em Grupo: ativar o módulo, conta (fase 2) e salas privadas com convites, membros, histórico e escolha
do que compartilhar (fase 3).

Cada estado tem uma vista própria numa pilha; toda chamada de rede roda em segundo plano (componentes/segundo_plano)
com os botões travados até a resposta. Nada aqui grava nas tabelas dos outros módulos."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QLineEdit, QMessageBox, QPushButton, QScrollArea,
                               QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from organizador.grupo.backend.base import ErroGrupo, ErroRede, ErroServidor
from organizador.grupo.config import ConfigInvalida
from organizador.ui.componentes.base import CabecalhoTela, marcar, rotulo
from organizador.ui.componentes.icones import com_icone
from organizador.ui.componentes.dialogos_grupo import (DialogoCodigo, DialogoEntrar, DialogoNovoConvite,
                                                       DialogoPrivacidade, DialogoSala)
from organizador.ui.componentes.segundo_plano import executar
from organizador.ui.paginas.config import _cartao, coluna_limitada
from organizador.ui.paginas.grupo_salas import VistaSala, VistaSalas
from organizador.ui.tema.paleta import P

AVISO_PRIVACIDADE = (
    "Ao ativar, nada é enviado sozinho. Nesta versão o servidor guarda sua conta (e-mail e nome de exibição), as "
    "salas em que você está e o que você escolheu compartilhar em cada uma (tudo começa desligado). Tarefas, notas, "
    "anotações e o histórico de estudo continuam só neste computador.")


def mensagem_de(e):
    """Texto para o usuário a partir de qualquer falha (sem detalhes técnicos, sem dados sensíveis)."""
    if isinstance(e, (ErroGrupo, ConfigInvalida)):
        return str(e)
    if isinstance(e, ModuleNotFoundError):
        return (f"Falta instalar a biblioteca {e.name or 'de rede'}. Feche o programa, rode no PowerShell: "
                "python -m pip install httpx keyring  e abra o programa de novo.")
    if type(e).__name__ == "CofreIndisponivel":
        return ("Não foi possível usar o Cofre de Credenciais do Windows para guardar o login. "
                "Sem ele, o app não guarda a sessão.")
    return f"Erro inesperado ({type(e).__name__}). O resto do programa não foi afetado."


def _botao(txt, fn, principal=False):
    b = QPushButton(txt)
    b.setMinimumHeight(36)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if principal:
        b.setObjectName("principal")
    b.clicked.connect(fn)
    return b


def _campo(dica, senha=False, nome_acessivel=None):
    c = QLineEdit()
    c.setPlaceholderText(dica)
    c.setMinimumHeight(36)
    c.setAccessibleName(nome_acessivel or dica)
    if senha:
        c.setEchoMode(QLineEdit.EchoMode.Password)
    return c


def _rotulo_campo(txt, campo):
    r = rotulo(txt, "apoio", "mut")
    r.setBuddy(campo)
    return r


class PaginaGrupo(QWidget):
    def __init__(self, ctx, navegar):
        super().__init__()
        self.setObjectName("pagina")
        self.ctx, self.navegar = ctx, navegar
        self._ocupado = False
        self._restaurou = False  # já tentou retomar o login salvo nesta abertura do programa
        self._perfil = None
        self._conta_vista = None  # muda quando o Contexto é reaberto (ex.: backup restaurado)
        ctx.eventos.ouvir("grupo_alterado", lambda *_: self.reiniciar())
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 24)
        v.setSpacing(16)
        self.cab = CabecalhoTela("grupo", "Estudos em Grupo", "Estude junto com seus colegas, no seu ritmo.")
        self.b_h_entrar = _botao("Entrar com convite", self._entrar_convite)
        self.b_h_criar = _botao("Criar sala", self._criar_sala, principal=True)
        self.b_h_conta = _botao("", self._ir_conta)  # só ícone, para caber na janela mínima
        com_icone(self.b_h_conta, "config", P["tx"], 18)
        self.b_h_conta.setToolTip("Minha conta")
        self.b_h_conta.setAccessibleName("Minha conta")
        self.b_h_conta.setFixedWidth(40)
        for b in (self.b_h_entrar, self.b_h_criar, self.b_h_conta):
            b.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)  # não cortar o texto do botão
        self.cab.adicionar(self.b_h_entrar, self.b_h_criar, self.b_h_conta)
        v.addWidget(self.cab)
        self.msg = rotulo("", "compacto", quebra=True)
        self.msg.setVisible(False)
        self.msg.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.msg)
        self.pilha = QStackedWidget()
        rolagem = QScrollArea()  # os formulários rolam quando a janela é baixa
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setWidget(self.pilha)
        v.addWidget(rolagem, 1)
        self.vistas = {}
        for nome, fabrica in (("desligado", self._v_desligado), ("sem_servidor", self._v_sem_servidor),
                              ("carregando", self._v_carregando), ("offline", self._v_offline),
                              ("desconectado", self._v_desconectado), ("conta", self._v_conectado),
                              ("salas", self._v_salas), ("sala", self._v_sala)):
            w = fabrica()
            self.vistas[nome] = w
            self.pilha.addWidget(w)

    # ---------- vistas ----------
    @staticmethod
    def _vista(*cartoes, lado_a_lado=False):
        externo = QWidget()
        ve = QVBoxLayout(externo)
        ve.setContentsMargins(0, 0, 0, 0)
        if lado_a_lado:
            linha = QHBoxLayout()
            linha.setSpacing(16)
            for c in cartoes:
                c.setMaximumWidth(480)
                linha.addWidget(c, 0, Qt.AlignmentFlag.AlignTop)
            linha.addStretch()
            ve.addLayout(linha)
        else:
            ve.addLayout(coluna_limitada(*cartoes))
        ve.addStretch()
        return externo

    def _v_desligado(self):
        c, vc = _cartao("grupo", "Estude junto com seus colegas",
                        "Crie salas privadas com sua turma, convide colegas e compare o tempo de estudo que cada um "
                        "escolher compartilhar. O resto do programa continua funcionando sem internet e sem conta.")
        vc.addWidget(rotulo(AVISO_PRIVACIDADE, "compacto", "mut", quebra=True))
        linha = QHBoxLayout()
        self.b_ativar = _botao("Ativar Estudos em Grupo", self._ativar, principal=True)
        linha.addWidget(self.b_ativar)
        linha.addStretch()
        vc.addLayout(linha)
        return self._vista(c)

    def _v_sem_servidor(self):
        c, vc = _cartao("config", "Falta conectar o servidor do grupo",
                        "Informe o endereço do projeto Supabase e a chave pública em Configurações > Estudos em Grupo. "
                        "Os dois ficam no painel do Supabase, em Project Settings > API Keys.")
        linha = QHBoxLayout()
        linha.addWidget(_botao("Abrir Configurações", lambda: self.navegar(4), principal=True))
        linha.addStretch()
        vc.addLayout(linha)
        return self._vista(c)

    def _v_carregando(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.addWidget(rotulo("Conectando ao servidor do grupo…", "corpo", "mut"))
        lay.addStretch()
        return w

    def _v_offline(self):
        c, vc = _cartao("atencao", "Não foi possível conectar ao servidor do grupo",
                        "Seu login continua salvo. Tarefas, Foco, Estatísticas e as outras abas funcionam normalmente. "
                        "O motivo está abaixo.")
        self.offline_det = rotulo("", "compacto", "mut", quebra=True)
        vc.addWidget(self.offline_det)
        linha = QHBoxLayout()
        self.b_tentar = _botao("Tentar de novo", self._tentar_restaurar, principal=True)
        linha.addWidget(self.b_tentar)
        linha.addStretch()
        vc.addLayout(linha)
        return self._vista(c)

    def _v_desconectado(self):
        ent, ve = _cartao("grupo", "Entrar", "Use o e-mail e a senha da sua conta do Estudos em Grupo.")
        self.e_email = _campo("seu@email.com", nome_acessivel="E-mail para entrar")
        self.e_senha = _campo("Senha", senha=True, nome_acessivel="Senha para entrar")
        self.e_senha.returnPressed.connect(self._entrar)
        for rot, campo in (("E-mail", self.e_email), ("Senha", self.e_senha)):
            ve.addWidget(_rotulo_campo(rot, campo))
            ve.addWidget(campo)
        acoes = QHBoxLayout()
        self.b_entrar = _botao("Entrar", self._entrar, principal=True)
        self.b_esqueci = _botao("Esqueci minha senha", self._esqueci)
        self.b_esqueci.setObjectName("link")
        acoes.addWidget(self.b_entrar)
        acoes.addWidget(self.b_esqueci)
        acoes.addStretch()
        ve.addLayout(acoes)

        nova, vn = _cartao("novo", "Criar conta", "Senha com pelo menos 8 caracteres, com letras e números. "
                                                  "Você vai receber um e-mail para confirmar o endereço.")
        self.c_nome = _campo("Como seus colegas vão te ver", nome_acessivel="Nome de exibição")
        self.c_email = _campo("seu@email.com", nome_acessivel="E-mail para a nova conta")
        self.c_senha = _campo("Senha", senha=True, nome_acessivel="Senha da nova conta")
        self.c_conf = _campo("Repita a senha", senha=True, nome_acessivel="Confirmação da senha")
        self.c_conf.returnPressed.connect(self._cadastrar)
        self.c_nome.setMaxLength(40)
        for rot, campo in (("Nome de exibição", self.c_nome), ("E-mail", self.c_email), ("Senha", self.c_senha),
                           ("Confirmar senha", self.c_conf)):
            vn.addWidget(_rotulo_campo(rot, campo))
            vn.addWidget(campo)
        acoes = QHBoxLayout()
        self.b_criar = _botao("Criar conta", self._cadastrar, principal=True)
        self.b_reenviar = _botao("Reenviar e-mail de confirmação", self._reenviar)
        self.b_reenviar.setVisible(False)
        acoes.addWidget(self.b_criar)
        acoes.addWidget(self.b_reenviar)
        acoes.addStretch()
        vn.addLayout(acoes)
        return self._vista(ent, nova, lado_a_lado=True)

    def _v_salas(self):
        self.v_salas = VistaSalas()
        self.v_salas.abrir.connect(lambda s: self._abrir_sala(s.id))
        return self.v_salas

    def _v_sala(self):
        self.v_sala = VistaSala()
        self.v_sala.voltar.connect(lambda: self._ir_salas())
        self.v_sala.acao.connect(self._acao_sala)
        self.v_sala.acao_membro.connect(self._acao_membro)
        self.v_sala.revogar.connect(self._revogar)
        return self.v_sala

    def _v_conectado(self):
        perfil, vp = _cartao("grupo", "Sua conta", "É assim que você vai aparecer para os colegas das suas salas.")
        self.l_email = rotulo("", "compacto", "mut")
        vp.addWidget(self.l_email)
        self.p_nome = _campo("Nome de exibição", nome_acessivel="Nome de exibição")
        self.p_nome.setMaxLength(40)
        self.p_nome.returnPressed.connect(self._salvar_nome)
        vp.addWidget(_rotulo_campo("Nome de exibição", self.p_nome))
        linha = QHBoxLayout()
        linha.addWidget(self.p_nome, 1)
        self.b_salvar_nome = _botao("Salvar nome", self._salvar_nome)
        linha.addWidget(self.b_salvar_nome)
        vp.addLayout(linha)
        acoes = QHBoxLayout()
        self.b_voltar_salas = _botao("Voltar às salas", lambda: self._ir_salas())
        acoes.addWidget(self.b_voltar_salas)
        self.b_sair = _botao("Sair da conta", self._sair)
        self.b_excluir = _botao("Excluir conta…", self._excluir)
        marcar(self.b_excluir, tom="perigo")
        acoes.addWidget(self.b_sair)
        acoes.addWidget(self.b_excluir)
        acoes.addStretch()
        vp.addLayout(acoes)

        prox, vx = _cartao("info", "Próximas versões",
                           "Na próxima versão o programa começa a enviar o resumo diário do seu estudo, só para as "
                           "salas e só os itens que você ligou. Depois vêm os gráficos comparados e o ranking opcional.")
        return self._vista(perfil, prox)

    # ---------- estado ----------
    def _mostrar(self, nome):
        self.pilha.setCurrentWidget(self.vistas[nome])
        conectado = nome in ("salas", "sala", "conta")
        for b in (self.b_h_entrar, self.b_h_criar, self.b_h_conta):
            b.setVisible(conectado)
        subs = {"salas": "Suas salas de estudo privadas.", "sala": "Sala de estudo privada.",
                "conta": "Conectado ao servidor do grupo.",
                "desconectado": "Entre ou crie uma conta para usar as salas.",
                "offline": "Não conectado agora; o resto do programa funciona normalmente."}
        self.cab.sub.setText(subs.get(nome, "Estude junto com seus colegas, no seu ritmo."))

    def _aviso(self, texto="", tom="mut"):
        self.msg.setText(texto)
        marcar(self.msg, tom=tom)
        self.msg.setVisible(bool(texto))

    def _ocupar(self, on):
        self._ocupado = on
        for nome in ("b_ativar", "b_tentar", "b_entrar", "b_esqueci", "b_criar", "b_reenviar", "b_salvar_nome",
                     "b_sair", "b_excluir", "b_h_entrar", "b_h_criar", "b_h_conta", "b_voltar_salas"):
            getattr(self, nome).setEnabled(not on)
        self.setCursor(Qt.CursorShape.BusyCursor if on else Qt.CursorShape.ArrowCursor)

    def _rodar(self, fn, ok, rotulo_falha=None):
        """Roda `fn` em segundo plano; erros viram aviso em vermelho (e Sem internet vira a vista offline)."""
        if self._ocupado:
            return
        self._ocupar(True)

        def deu_certo(r):
            self._ocupar(False)
            ok(r)

        def falhou(e):
            self._ocupar(False)
            if isinstance(e, (ErroRede, ErroServidor)) and rotulo_falha == "restaurar":
                self.offline_det.setText(mensagem_de(e))
                self._mostrar("offline")
                self._aviso()
                return
            if self.conta.estado() == "desconectado" and self.pilha.currentWidget() in (
                    self.vistas["conta"], self.vistas["salas"], self.vistas["sala"]):
                self._mostrar("desconectado")  # sessão expirou no meio do caminho
            elif self.pilha.currentWidget() is self.vistas["carregando"]:
                self.offline_det.setText(mensagem_de(e))
                self._mostrar("offline")  # nunca deixar a tela presa em "Conectando…"
                self._aviso()
                return
            self._aviso(mensagem_de(e), "perigo")

        executar(fn, deu_certo, falhou)

    @property
    def conta(self):
        return self.ctx.conta_grupo()

    def atualizar(self):
        cfg = self.ctx.grupo_config
        if not cfg.ligado():
            self._aviso()
            self._mostrar("desligado")
            return
        if cfg.servidor() is None:
            self._aviso()
            self._mostrar("sem_servidor")
            return
        if self.conta is not self._conta_vista:
            self._conta_vista = self.conta
            self.reiniciar()
        estado = self.conta.estado()
        if estado == "conectado":
            if self.pilha.currentWidget() is self.vistas["sala"] and self.v_sala.sala is not None:
                self._abrir_sala(self.v_sala.sala.id)
            elif self.pilha.currentWidget() is self.vistas["conta"]:
                self._carregar_perfil()
            else:
                self._ir_salas()
        elif not self._restaurou:
            self._tentar_restaurar()
        elif self.pilha.currentWidget() is not self.vistas["offline"]:
            self._mostrar("desconectado")
            if not self.e_email.text():
                self.e_email.setText(cfg.email() or "")

    def _tentar_restaurar(self):
        self._mostrar("carregando")
        self._aviso()

        def ok(sessao):
            self._restaurou = True
            self._guardar_email()
            if sessao is None:
                self.e_email.setText(self.ctx.grupo_config.email() or "")
                self._mostrar("desconectado")
            else:
                self._ir_salas()

        self._rodar(self.conta.restaurar, ok, "restaurar")

    def _carregar_perfil(self, forcar=False):
        s = self.conta.sessao
        self.l_email.setText(f"E-mail: {s.email}" if s else "")
        if self._perfil is not None and not forcar:
            return

        def ok(p):
            self._perfil = p
            self.p_nome.setText(p.nome_exibicao)

        self._rodar(self.conta.perfil, ok)

    def _guardar_email(self):
        """Grava (na thread da interface) o e-mail da última conta usada, só para preencher o campo da próxima vez."""
        email = self.conta.ultimo_email
        if email and email != self.ctx.grupo_config.email():
            self.ctx.grupo_config.definir_email(email)

    # ---------- ações ----------
    def _ativar(self):
        self.ctx.grupo_config.definir_ligado(True)
        self.atualizar()

    def _entrar(self):
        email, senha = self.e_email.text(), self.e_senha.text()

        def ok(_):
            self._guardar_email()
            self.e_senha.clear()
            self._aviso()
            self._perfil = None
            self._ir_salas()

        self._rodar(lambda: self.conta.entrar(email, senha), ok)

    def _cadastrar(self):
        dados = (self.c_nome.text(), self.c_email.text(), self.c_senha.text(), self.c_conf.text())

        def ok(entrou):
            self._guardar_email()
            self.c_senha.clear()
            self.c_conf.clear()
            if entrou:
                self._aviso()
                self._perfil = None
                self._ir_salas()
            else:
                self.e_email.setText(self.ctx.grupo_config.email() or "")
                self.b_reenviar.setVisible(True)
                self._aviso(f"Enviamos um link de confirmação para {self.ctx.grupo_config.email()}. Depois de "
                            "confirmar, entre com seu e-mail e senha. Se o e-mail já tinha conta, use Entrar.", "ok")

        self._rodar(lambda: self.conta.cadastrar(*dados), ok)

    def _reenviar(self):
        email = self.c_email.text() or self.ctx.grupo_config.email() or ""
        self._rodar(lambda: self.conta.reenviar_confirmacao(email),
                    lambda _: self._aviso(f"Link de confirmação reenviado para {email.strip().lower()}.", "ok"))

    def _esqueci(self):
        email = self.e_email.text()
        self._rodar(lambda: self.conta.recuperar_senha(email),
                    lambda _: self._aviso("Se houver uma conta com esse e-mail, enviamos um link para criar uma nova "
                                          "senha.", "ok"))

    def _salvar_nome(self):
        nome = self.p_nome.text()

        def ok(p):
            self._perfil = p
            self.p_nome.setText(p.nome_exibicao)
            self._aviso("Nome salvo.", "ok")

        self._rodar(lambda: self.conta.atualizar_nome(nome), ok)

    def _sair(self):
        def ok(_):
            self._perfil = None
            self.p_nome.clear()
            self._aviso("Você saiu da conta neste computador.", "mut")
            self._mostrar("desconectado")

        self._rodar(self.conta.sair, ok)

    def _excluir(self):
        r = QMessageBox.warning(
            self, "Excluir conta",
            "Isso apaga sua conta e seu perfil no servidor do grupo, e não pode ser desfeito. As salas que você "
            "criou também são apagadas, para todos os membros.\n\n"
            "Os dados deste computador (tarefas, disciplinas, sessões de estudo) não são tocados.\n\n"
            "Excluir a conta?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if r != QMessageBox.StandardButton.Yes:
            return

        def ok(_):
            self.ctx.grupo_config.definir_email(None)
            self._perfil = None
            self.p_nome.clear()
            self.e_email.clear()
            self._aviso("Conta excluída do servidor. Seus dados locais continuam aqui.", "ok")
            self._mostrar("desconectado")

        self._rodar(self.conta.excluir_conta, ok)

    # ---------- salas (fase 3) ----------
    @property
    def salas(self):
        return self.ctx.salas_grupo()

    def _confirmar(self, titulo, texto, perigo=False):
        f = QMessageBox.warning if perigo else QMessageBox.question
        r = f(self, titulo, texto, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
              QMessageBox.StandardButton.Cancel)
        return r == QMessageBox.StandardButton.Yes

    def _ir_salas(self, aviso=None):
        def ok(lista):
            self.v_salas.mostrar(lista)
            self._mostrar("salas")
            self._aviso(aviso or "", "ok" if aviso else "mut")

        self._rodar(self.salas.minhas_salas, ok)

    def _ir_conta(self):
        self._aviso()
        self._mostrar("conta")
        self._carregar_perfil()

    def _abrir_sala(self, sala_id, perguntar_privacidade=False, aviso=None, manter_aba=False):
        def ok(d):
            self.v_sala.mostrar(d, manter_aba=manter_aba)
            self._mostrar("sala")
            self._aviso(aviso or "", "ok" if aviso else "mut")
            if perguntar_privacidade:
                self._privacidade(d, primeira_vez=True)

        self._rodar(lambda: self.salas.detalhes(sala_id), ok)

    def _recarregar_sala(self, aviso=None):
        self._abrir_sala(self.v_sala.sala.id, aviso=aviso, manter_aba=True)

    def _criar_sala(self):
        d = DialogoSala(parent=self)
        if not d.exec():
            return
        dados = d.dados()
        self._rodar(lambda: self.salas.criar(*dados),
                    lambda sid: self._abrir_sala(sid, perguntar_privacidade=True, aviso="Sala criada. Agora convide "
                                                 "seus colegas pelo botão Convidar."))

    def _entrar_convite(self):
        d = DialogoEntrar(self)
        if not d.exec():
            return
        codigo = d.valor()
        self._rodar(lambda: self.salas.entrar(codigo),
                    lambda sid: self._abrir_sala(sid, perguntar_privacidade=True, aviso="Você entrou na sala."))

    def _privacidade(self, d=None, primeira_vez=False):
        sala = self.v_sala.sala
        atual = d["permissoes"] if d else None

        def abrir(perm):
            dlg = DialogoPrivacidade(sala.nome, perm, primeira_vez, self)
            if not dlg.exec():
                return
            escolha = dlg.valor()
            self._rodar(lambda: self.salas.salvar_permissoes(sala.id, escolha),
                        lambda _: self._recarregar_sala("Escolhas de compartilhamento salvas."))

        if atual is not None:
            abrir(atual)
        else:
            self._rodar(lambda: self.salas.permissoes(sala.id), abrir)

    def _acao_sala(self, acao):
        sala = self.v_sala.sala
        if acao == "convidar":
            d = DialogoNovoConvite(sala.nome, self)
            if not d.exec():
                return
            dias, usos = d.valores()

            def mostrar(codigo):
                DialogoCodigo(codigo, dias, usos, self).exec()
                self._recarregar_sala()

            self._rodar(lambda: self.salas.gerar_convite(sala.id, dias, usos), mostrar)
        elif acao == "privacidade":
            self._privacidade()
        elif acao == "editar":
            d = DialogoSala(sala, self)
            if d.exec():
                dados = d.dados()
                self._rodar(lambda: self.salas.editar(sala.id, *dados), lambda _: self._recarregar_sala("Sala atualizada."))
        elif acao in ("arquivar", "reativar"):
            arquivar = acao == "arquivar"
            if arquivar and not self._confirmar(
                    "Arquivar sala", f"Arquivar {sala.nome}? Os convites ativos são revogados e ninguém novo entra até "
                                     "você reativar. Os membros continuam na sala."):
                return
            self._rodar(lambda: self.salas.arquivar(sala.id, arquivar),
                        lambda _: self._recarregar_sala("Sala arquivada." if arquivar else "Sala reativada."))
        elif acao == "excluir":
            if self._confirmar("Excluir sala", f"Excluir {sala.nome} para todos os membros? Membros, convites e "
                                               "histórico da sala são apagados e isso não pode ser desfeito.",
                               perigo=True):
                self._rodar(lambda: self.salas.excluir(sala.id), lambda _: self._ir_salas("Sala excluída."))
        elif acao == "sair":
            if self._confirmar("Sair da sala", f"Sair de {sala.nome}? Para voltar, você vai precisar de um novo "
                                               "convite."):
                self._rodar(lambda: self.salas.sair(sala.id), lambda _: self._ir_salas("Você saiu da sala."))

    def _acao_membro(self, acao, m):
        sala = self.v_sala.sala
        if acao in ("moderador", "membro"):
            novo = "moderador" if acao == "moderador" else "membro comum"
            self._rodar(lambda: self.salas.definir_papel(sala.id, m.usuario_id, acao),
                        lambda _: self._recarregar_sala(f"{m.nome} agora é {novo}."))
        elif acao == "transferir":
            if self._confirmar("Transferir sala", f"Transferir {sala.nome} para {m.nome}? Você vira moderador e "
                                                  f"{m.nome} passa a ser o dono, com controle total da sala.",
                               perigo=True):
                self._rodar(lambda: self.salas.transferir(sala.id, m.usuario_id),
                            lambda _: self._recarregar_sala(f"A sala agora é de {m.nome}."))
        elif acao == "remover":
            if self._confirmar("Remover da sala", f"Remover {m.nome} de {sala.nome}? A pessoa só volta com um novo "
                                                  "convite.", perigo=True):
                self._rodar(lambda: self.salas.remover(sala.id, m.usuario_id),
                            lambda _: self._recarregar_sala(f"{m.nome} foi removido da sala."))
        elif acao == "denunciar":
            motivo, ok = QInputDialog.getMultiLineText(
                self, "Denunciar", f"Conte o que aconteceu com {m.nome} (5 a 500 caracteres). Só o dono da sala vê "
                                   "a denúncia.")
            if ok:
                self._rodar(lambda: self.salas.denunciar(sala.id, m.usuario_id, motivo),
                            lambda _: self._aviso("Denúncia enviada ao dono da sala.", "ok"))

    def _revogar(self, convite):
        if self._confirmar("Revogar convite", "Revogar este convite? Quem ainda não usou o código não consegue mais "
                                              "entrar com ele."):
            self._rodar(lambda: self.salas.revogar_convite(convite.id), lambda _: self._recarregar_sala("Convite "
                                                                                                         "revogado."))

    def reiniciar(self):
        """Chamado quando a configuração do grupo muda em Configurações (servidor trocado, módulo desligado)."""
        self._restaurou = False
        self._perfil = None
        self._aviso()
