import math
import time

from PySide6.QtCore import QPoint, QPropertyAnimation, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtWidgets import (QCheckBox, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from organizador.servicos.foco_servico import MIN_PARCIAL_S
from organizador.ui.componentes.base import CabecalhoTela, CartaoCor, QuadroIcone, marcar, rotulo
from organizador.ui.componentes.cronometro_circular import CronometroCircular
from organizador.ui.componentes.dialogo_estudo_manual import DialogoEstudoManual
from organizador.ui.componentes.dialogo_foco_config import DialogoFocoConfig
from organizador.ui.componentes.foco_comum import duracao, perguntar_concluir
from organizador.ui.componentes.icones import RotuloIcone, com_icone, qicone
from organizador.ui.tema.foco_visual import F, estado_visual, hms, marcador, mmss, tempo_curto
from organizador.ui.tema.paleta import P
from organizador.utilitarios.datas import fmt

ABAS = (("recentes", "Recentes"), ("tarefas", "Tarefas"), ("disciplinas", "Disciplinas"))
MAX_CARTOES = 60
SEGUNDOS_CONCLUIDA = 60  # por quanto tempo o anel fica verde depois de uma sessão concluída

# os estilos da aba Foco estão na folha única (tema/estilo.py, bloco FOCO), por objectName


class _Cartao(CartaoCor):
    """Cartão clicável da lista de seleção (uma tarefa ou uma disciplina)."""

    def __init__(self, titulo, sub, direita, cor, selecionado, icone, ao_clicar):
        super().__init__(fundo="#12304A" if selecionado else F["sec"], borda=F["ciano"] if selecionado else F["borda"],
                         raio=12, realce=F["ciano"], focavel=True)
        self.ao_clicar, self.titulo, self.selecionado = ao_clicar, titulo, selecionado
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(titulo + (" (selecionado)" if selecionado else ""))
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 10, 12, 10)
        h.addWidget(QuadroIcone(icone, cor, 34, raio=9, modo="solido"))  # `icone` = chave de tema/icones.py
        v = QVBoxLayout()
        v.setSpacing(1)
        t = rotulo(titulo, "corpo", peso="medio", quebra=True)
        # prazo vai na 2ª linha, ao lado da disciplina: numa coluna própria ele era cortado em painéis estreitos.
        # Se faltar espaço, quem encolhe (com "…") é o nome da disciplina; o prazo fica sempre inteiro.
        linha2 = QHBoxLayout()
        linha2.setSpacing(6)
        linha2.addWidget(rotulo(sub, "corpo", "mut", elidir=True), 1)
        if direita:
            linha2.addWidget(rotulo(direita, "corpo", "mut"))
        v.addWidget(t)
        v.addLayout(linha2)
        h.addLayout(v, 1)
        marca = RotuloIcone("selecionado" if selecionado else "nao_selecionado", F["ciano"] if selecionado else F["borda"], 18)
        h.addWidget(marca)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self.ao_clicar()


class _FundoImersivo(QWidget):
    """Fundo escuro com ondas discretas (estático) da tela imersiva."""

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        for k, (alt, amp, alfa) in enumerate(((0.80, 26, 14), (0.86, 20, 20), (0.92, 14, 26))):
            c = QColor(F["ciano"])
            c.setAlpha(alfa)
            p.setPen(QPen(c, 1.5))
            path = QPainterPath()
            y0 = h * alt
            path.moveTo(0, y0)
            for x in range(0, int(w) + 8, 8):
                path.lineTo(x, y0 + amp * math.sin(x / w * 6.28 * (1.4 + k * 0.3) + k))
            p.drawPath(path)
        p.end()


class PaginaFoco(QWidget):
    """Aba Foco: ferramenta mínima de controle do tempo. Duas telas sobre o MESMO estado do FocoServico: preparação e
    imersiva (a sessão ativa entra sozinha na imersiva; Esc volta sem parar nada). Aqui não há histórico nem gráficos:
    essas consultas continuam no serviço para a futura aba Estatísticas."""

    imersivo = Signal(bool)  # a janela principal esconde/mostra o menu lateral

    def __init__(self, ctx):
        super().__init__()
        self.setObjectName("focoPagina")
        self.ctx, self.pendente = ctx, None
        self.em_imersivo, self._manual_sair, self._concluida_ate = False, False, 0.0
        self.aba, self._tot, self._lista_sig = "recentes", None, None
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        self.pilha = QStackedWidget()
        raiz.addWidget(self.pilha)
        self.pilha.addWidget(self._tela_preparacao())
        self.pilha.addWidget(self._tela_imersiva())
        self.efeito = QGraphicsOpacityEffect(self.pilha)
        self.efeito.setOpacity(1.0)
        self.pilha.setGraphicsEffect(self.efeito)
        self.fade = QPropertyAnimation(self.efeito, b"opacity", self)
        self.fade.setDuration(220)
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        esc = QShortcut(QKeySequence("Esc"), self)
        esc.setContext(Qt.ShortcutContext.WindowShortcut)
        esc.activated.connect(self.sair_imersivo)
        self.anim = QTimer(self)  # só anima o arco do modo livre; roda apenas com a aba visível
        self.anim.timeout.connect(self._animar)

    # ================= construção =================
    def _tela_preparacao(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(28, 22, 28, 22)
        h.setSpacing(22)
        esq = QVBoxLayout()
        esq.setSpacing(12)
        cab = CabecalhoTela("foco", "Foco", "Controle seu tempo de estudo e registre suas sessões.")
        self.engrenagem = com_icone(QPushButton(), "config", F["tx"], 20)
        self.engrenagem.setObjectName("redondo")
        self.engrenagem.setToolTip("Configurações do timer")
        self.engrenagem.setCursor(Qt.CursorShape.PointingHandCursor)
        self.engrenagem.setAccessibleName("Configurações do timer")
        cab.adicionar(self.engrenagem)
        esq.addWidget(cab)
        # seletor de modo
        caixa = QFrame()
        caixa.setObjectName("modoCaixa")
        hm = QHBoxLayout(caixa)
        hm.setContentsMargins(4, 4, 4, 4)
        hm.setSpacing(4)
        self.b_modo = {}
        for k, rot in (("pomodoro", "Pomodoro"), ("livre", "Cronômetro livre")):
            b = QPushButton(rot)
            b.setObjectName("modo")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, m=k: self._modo(m))
            self.b_modo[k] = b
            hm.addWidget(b)
        esq.addWidget(caixa, 0, Qt.AlignmentFlag.AlignHCenter)
        self.anel = CronometroCircular()
        esq.addWidget(self.anel, 1)
        # controles
        ctl = QHBoxLayout()
        ctl.setSpacing(14)
        ctl.addStretch()
        self.b_cfg = self._redondo("lista", "Configurar durações e ciclos", self._config)
        self.b_acao = com_icone(QPushButton("Iniciar foco"), "iniciar", P["sobre_acao"], 18)
        self.b_acao.setObjectName("iniciar")
        self.b_acao.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_acao.clicked.connect(lambda _=False: self._acao_principal())
        self.b_fim = com_icone(QPushButton("Finalizar"), "encerrar", F["tx"], 18)
        self.b_fim.setObjectName("secundario")
        self.b_fim.clicked.connect(lambda _=False: self._finalizar())
        self.b_dir = self._redondo("pausa_cafe", "Iniciar pausa", self._acao_direita)
        self.b_imersivo = self._redondo("imersivo", "Abrir modo imersivo", self.entrar_imersivo)
        for b in (self.b_cfg, self.b_acao, self.b_fim, self.b_dir, self.b_imersivo):
            ctl.addWidget(b)
        ctl.addStretch()
        esq.addLayout(ctl)
        # cartão da tarefa/disciplina selecionada
        self.cartao = QFrame()
        self.cartao.setObjectName("focoCartao")
        cv = QVBoxLayout(self.cartao)
        cv.setContentsMargins(18, 14, 18, 14)
        self.c_nome = rotulo("", "secao", quebra=True)
        self.c_det = QLabel()
        self.c_det.setObjectName("focoMut")
        self.c_det.setWordWrap(True)
        cv.addWidget(self.c_nome)
        cv.addWidget(self.c_det)
        mets = QHBoxLayout()
        self.m_val, self.m_leg, self.m_ap = [], [], []
        for i in range(3):
            if i:
                sep = QFrame()
                sep.setObjectName("sepV")
                sep.setFixedWidth(1)
                mets.addWidget(sep)
            col = QVBoxLayout()
            col.setSpacing(1)
            leg, val, ap = QLabel(), QLabel("—"), QLabel()
            leg.setObjectName("focoMut")
            marcar(val, papel="destaque")
            ap.setObjectName("focoMut")
            for x in (leg, val, ap):
                col.addWidget(x)
            self.m_leg.append(leg)
            self.m_val.append(val)
            self.m_ap.append(ap)
            mets.addLayout(col, 1)
        cv.addLayout(mets)
        esq.addWidget(self.cartao)
        h.addLayout(esq, 65)
        # ---- direita: seleção + registro manual ----
        dir_ = QVBoxLayout()
        dir_.setSpacing(14)
        self.painel = QFrame()
        self.painel.setObjectName("focoCartao")
        pv = QVBoxLayout(self.painel)
        pv.setContentsMargins(16, 16, 16, 16)
        sec = QLabel("Selecionar tarefa ou disciplina")
        marcar(sec, papel="secao")
        self.busca = QLineEdit()
        self.busca.setObjectName("focoBusca")
        self.busca.setPlaceholderText("Pesquisar tarefa ou disciplina...")
        self.busca.addAction(qicone("buscar", F["tx2"]), QLineEdit.ActionPosition.LeadingPosition)
        abas = QHBoxLayout()
        abas.setSpacing(0)
        self.b_aba = {}
        for k, rot in ABAS:
            b = QPushButton(rot)
            b.setObjectName("aba")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, a=k: self._aba(a))
            self.b_aba[k] = b
            abas.addWidget(b)
        abas.addStretch()
        self.chk = QCheckBox("Mostrar tarefas concluídas")
        self.chk.setObjectName("focoChk")
        self.aviso = QLabel("Finalize a sessão atual para trocar de alvo.")
        self.aviso.setObjectName("focoMut")
        self.aviso.setWordWrap(True)
        self.rol = QScrollArea()
        self.rol.setObjectName("focoRolagem")
        self.rol.setWidgetResizable(True)
        self.rol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.corpo = QWidget()
        self.lista = QVBoxLayout(self.corpo)
        self.lista.setContentsMargins(0, 0, 0, 0)
        self.lista.setSpacing(8)
        self.rol.setWidget(self.corpo)
        for x in (sec, self.busca):
            pv.addWidget(x)
        pv.addLayout(abas)
        pv.addWidget(self.chk)
        pv.addWidget(self.aviso)
        pv.addWidget(self.rol, 1)
        dir_.addWidget(self.painel, 1)
        self.b_manual = com_icone(QPushButton("Registrar estudo manualmente\nAdicione um estudo feito fora do cronômetro"), "notas", F["ciano"], 22)
        self.b_manual.setObjectName("cartaoManual")
        self.b_manual.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_manual.clicked.connect(lambda _=False: self._manual())
        dir_.addWidget(self.b_manual)
        h.addLayout(dir_, 35)
        # ligações
        self.engrenagem.clicked.connect(lambda _=False: self._config())
        self.busca.textChanged.connect(self._lista_montar)
        self.chk.toggled.connect(self._lista_montar)
        return w

    def _tela_imersiva(self):
        w = _FundoImersivo()
        w.setObjectName("focoImersivo")
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 18, 24, 28)
        topo = QHBoxLayout()
        topo.addStretch()
        self.b_sair = com_icone(QPushButton("Sair do modo imersivo  (Esc)"), "fechar", F["tx"])
        self.b_sair.setObjectName("sair")
        self.b_sair.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_sair.setToolTip("Volta à tela normal sem interromper a sessão")
        self.b_sair.clicked.connect(lambda _=False: self.sair_imersivo())
        topo.addWidget(self.b_sair)
        v.addLayout(topo)
        self.anel_i = CronometroCircular(imersivo=True)
        v.addWidget(self.anel_i, 1)
        ctl = QHBoxLayout()
        ctl.setSpacing(16)
        ctl.addStretch()
        self.i_pausa = com_icone(QPushButton("Pausar"), "pausar", P["sobre_acao"], 18)
        self.i_pausa.setObjectName("iniciar")
        self.i_pausa.setCursor(Qt.CursorShape.PointingHandCursor)
        self.i_pausa.clicked.connect(lambda _=False: self._pausar_retomar())
        self.i_fim = com_icone(QPushButton("Finalizar"), "encerrar", F["tx"], 18)
        self.i_fim.setObjectName("secundario")
        self.i_fim.clicked.connect(lambda _=False: self._finalizar())
        self.i_reset = self._redondo("restaurar", "Reiniciar sessão", self._reiniciar)
        for b in (self.i_pausa, self.i_fim, self.i_reset):
            ctl.addWidget(b)
        ctl.addStretch()
        v.addLayout(ctl)
        return w

    def _redondo(self, icone, dica, fn):
        """Botão circular só com ícone (o texto fica no tooltip)."""
        b = com_icone(QPushButton(), icone, F["tx"], 20)
        b.setObjectName("redondo")
        b.setToolTip(dica)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda _=False: fn())
        return b

    # ================= visibilidade / animação =================
    def showEvent(self, ev):
        super().showEvent(ev)
        self.anim.start(100)

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self.anim.stop()

    @Slot()

    def _animar(self):
        if self.anel.girando or self.anel_i.girando:
            (self.anel_i if self.em_imersivo else self.anel).update()

    # ================= telas =================
    def _trocar(self, imersivo):
        if imersivo == self.em_imersivo:
            return
        self.em_imersivo = imersivo
        self.pilha.setCurrentIndex(1 if imersivo else 0)
        self.fade.stop()
        self.fade.start()
        self.imersivo.emit(imersivo)

    def entrar_imersivo(self):
        if self.ctx.foco.ativa():
            self._manual_sair = False
            self._trocar(True)
            self.refrescar()

    @Slot()

    def sair_imersivo(self):
        """Esc / botão: volta à tela normal. A sessão NÃO é interrompida."""
        if self.em_imersivo and self.isVisible():
            self._manual_sair = True
            self._trocar(False)
            self.refrescar()

    # ================= atualização =================
    def atualizar(self):
        self._tot = None
        self._lista_montar()
        self.refrescar()
        if self.pendente:  # sessão que terminou enquanto o usuário estava em outra aba
            ev, self.pendente = self.pendente, None
            self.concluiu(ev)

    def _alvo(self, a):
        """Alvo exibido: (nome, detalhes, tarefa|None, disciplina|None, ('tarefa'|'disciplina', id)|None, aviso)."""
        f = self.ctx.foco
        if a and a["alvo"] == "disciplina":
            d = self.ctx.disciplinas.obter(a["disciplina_id"]) if a["disciplina_id"] else None
            nome = d["nome"] if d else (a["disciplina_nome"] or "Sem disciplina")
            return nome, "Estudo direto na disciplina (sem tarefa)", None, d, ("disciplina", d["id"]) if d else None, ""
        if a:
            c = f.tarefa_contexto(a["tarefa_id"])
            t, aviso = c["tarefa"], ""
            if c["situacao"] == "excluida":
                aviso = "A tarefa desta sessão foi excluída: a sessão continua e será registrada com o título original."
            elif c["situacao"] == "concluida":
                aviso = "A tarefa já foi concluída: a sessão continua normalmente."
            return (t["titulo"] if t else a["tarefa_titulo"], "", t, c["disciplina"], ("tarefa", t["id"]) if t else None, aviso)
        sel = f.tarefa_selecionada()
        if sel:
            c = f.tarefa_contexto(sel["id"])
            return sel["titulo"], "", sel, c["disciplina"], ("tarefa", sel["id"]), \
                "Tarefa já concluída: iniciar pede confirmação." if sel["status"] == "concluida" else ""
        d = f.disciplina_selecionada()
        if d:
            return d["nome"], "Estudo direto na disciplina (sem tarefa)", None, d, ("disciplina", d["id"]), ""
        return None, "", None, None, None, ("A tarefa ou disciplina selecionada não está mais disponível. Escolha outra ao lado."
                                            if f.selecao_invalida() else "")

    def _totais(self, alvo):
        """Tempo já estudado no alvo + estudado hoje (do histórico, uma vez por atualização; não muda enquanto a sessão corre)."""
        if self._tot is None or self._tot[0] != alvo:
            f = self.ctx.foco
            if alvo and alvo[0] == "tarefa":
                tempo = f.acumulado(alvo[1])["tempo_s"]
            elif alvo:
                tempo = f.tempo_disciplina(alvo[1])["tempo_s"]
            else:
                tempo = 0
            self._tot = (alvo, tempo, f.resumo()["tempo_hoje_s"])
        return self._tot[1], self._tot[2]

    def refrescar(self):
        """Parte leve (1x por segundo, pela janela principal): anel, textos, botões e métricas. Tudo vem do serviço."""
        f = self.ctx.foco
        a = f.ativa()
        modo = a["modo"] if a else f.modo()
        if not a and self.em_imersivo:  # sessão acabou/foi finalizada: volta à preparação
            self._manual_sair = False
            self._trocar(False)
        recente = not a and time.monotonic() < self._concluida_ate
        rotulo, cor, _est = estado_visual(a, modo, recente)
        if a:
            texto = marcador(a)
            prog = None if a["modo"] == "livre" else (a["decorrido_s"] / a["duracao_planejada_s"] if a["duracao_planejada_s"] else 0.0)
        else:
            texto = hms(0) if modo == "livre" else mmss(f.config()["foco_min"] * 60)
            prog = None if modo == "livre" else (1.0 if recente else 0.0)
        ciclo = f.ciclo() if modo == "pomodoro" else None
        girando = bool(a) and a["estado"] == "running" and a["modo"] == "livre"
        for an in (self.anel, self.anel_i):
            an.definir(texto, rotulo, cor, prog, ciclo, girando)
        # modo
        for k, b in self.b_modo.items():
            b.setChecked(k == modo)
            b.setEnabled(not a)
        # botões da preparação
        pausado = bool(a) and a["estado"] == "paused"
        foco_ativo = bool(a) and a["tipo"] == "foco"
        livre = modo == "livre"
        nome, det, tarefa, disc, alvo, aviso = self._alvo(a)
        if a:
            self.b_acao.setText("Retomar" if pausado else "Pausar")
        else:
            self.b_acao.setText("Iniciar estudo" if livre else "Iniciar foco")
        com_icone(self.b_acao, "pausar" if a and not pausado else "iniciar", P["sobre_acao"], 18)
        self.b_acao.setEnabled(bool(a) or alvo is not None)
        self.b_fim.setVisible(bool(a))
        com_icone(self.b_dir, "restaurar" if a else "pausa_cafe", F["tx"], 20)
        self.b_dir.setToolTip("Reiniciar sessão" if a else f"Iniciar {'pausa longa' if f.sugerir_pausa() == 'pausa_longa' else 'pausa curta'}")
        self.b_dir.setVisible(foco_ativo or (not a and not livre))
        self.b_imersivo.setVisible(bool(a) and not self.em_imersivo)
        # botões da imersiva
        self.i_pausa.setText("Retomar" if pausado else "Pausar")
        com_icone(self.i_pausa, "iniciar" if pausado else "pausar", P["sobre_acao"], 18)
        self.i_reset.setVisible(foco_ativo)
        # painel de seleção
        self.painel.setEnabled(not a)
        self.aviso.setVisible(bool(a))
        # cartão do alvo
        if nome:
            self.c_nome.setText(nome)
            partes = [det] if det else []
            if tarefa:
                partes += [disc["nome"] if disc else "Sem disciplina",
                           (f"prazo {fmt(tarefa['prazo'])}" + (f" às {tarefa['hora']}" if tarefa.get("hora") else "")) if tarefa["prazo"] else "sem prazo"]
            self.c_det.setText("  ·  ".join(partes) + (f"\n{aviso}" if aviso else ""))
        else:
            self.c_nome.setText("Nenhuma tarefa ou disciplina selecionada")
            self.c_det.setText(aviso or "Escolha uma tarefa ou disciplina no painel ao lado para iniciar.")
        tempo_alvo, hoje = self._totais(alvo)
        # sessão atual: tempo REAL estudado; a duração planejada fica separada (25 min planejados nunca aparecem como estudados)
        if a and foco_ativo:
            atual = tempo_curto(a["decorrido_s"]) if a["decorrido_s"] >= 60 else f"{a['decorrido_s']} s"
        else:
            atual = "0 min"
        plan = "sem duração definida" if livre else f"planejada: {tempo_curto(a['duracao_planejada_s'] if a else f.config()['foco_min'] * 60)}"
        if a and not foco_ativo:
            atual, plan = "pausa", f"{tempo_curto(a['duracao_planejada_s'])} (não conta como estudo)"
        leg2 = "Tempo nesta tarefa" if (not alvo or alvo[0] == "tarefa") else "Tempo nesta disciplina"
        dados = (("Sessão atual", atual, plan), (leg2, tempo_curto(tempo_alvo) if tempo_alvo else "0 min", "estudado"),
                 ("Estudado hoje", tempo_curto(hoje) if hoje else "0 min", "tempo registrado"))
        for i, (leg, val, ap) in enumerate(dados):
            self.m_leg[i].setText(leg)
            self.m_val[i].setText(val)
            self.m_ap[i].setText(ap)
        # com sessão ativa fora do imersivo, entra no imersivo só quando o usuário pede (botão imersivo); o início já entra sozinho

    # ================= seleção =================
    def _aba(self, k):
        self.aba, self._lista_sig = k, None
        self._lista_montar()

    def _lista_montar(self, *_):
        for k, b in self.b_aba.items():
            b.setChecked(k == self.aba)
        self.chk.setVisible(self.aba == "tarefas")
        f = self.ctx.foco
        busca = self.busca.text().strip().lower()
        sel_t, sel_d = f.tarefa_selecionada(), f.disciplina_selecionada()
        discs = {d["id"]: d for d in self.ctx.disciplinas.listar()}
        itens = []  # (chave, widget-args)

        def tarefa(t):
            d = discs.get(t["disciplina_id"])
            prazo = f"· prazo {fmt(t['prazo'])[:5]}" if t["prazo"] else "· sem prazo"
            itens.append((("t", t["id"]), (t["titulo"], d["nome"] if d else "Sem disciplina",
                                           prazo, d["cor"] if d else F["borda"], bool(sel_t and sel_t["id"] == t["id"]),
                                           "concluidas" if t["status"] == "concluida" else "tarefas",
                                           lambda i=t["id"]: self._escolher("tarefa", i))))

        def disciplina(d):
            itens.append((("d", d["id"]), (d["nome"], "Estudar sem tarefa específica", "", d["cor"],
                                           bool(sel_d and sel_d["id"] == d["id"]), "disciplinas", lambda i=d["id"]: self._escolher("disciplina", i))))

        if self.aba == "recentes":
            for r in f.recentes(8):
                if r["alvo"] == "tarefa" and (not busca or busca in r["tarefa"]["titulo"].lower()):
                    tarefa(r["tarefa"])
                elif r["alvo"] == "disciplina" and (not busca or busca in r["disciplina"]["nome"].lower()):
                    disciplina(r["disciplina"])
            vazio = "Nenhum estudo recente ainda. Use as abas Tarefas ou Disciplinas."
        elif self.aba == "tarefas":
            for t in f.tarefas_disponiveis(busca or None, self.chk.isChecked())[:MAX_CARTOES]:
                tarefa(t)
            vazio = "Nenhuma tarefa encontrada."
        else:
            for d in (x for x in discs.values() if not x["arquivada"]):  # arquivadas não são oferecidas como novo alvo
                if not busca or busca in d["nome"].lower():
                    disciplina(d)
            vazio = "Nenhuma disciplina cadastrada." if not any(not x["arquivada"] for x in discs.values()) else "Nenhuma disciplina encontrada."
        sig = (self.aba, tuple((k, a[0], a[4]) for k, a in itens))
        if sig == self._lista_sig:
            return
        self._lista_sig = sig
        while self.lista.count():
            it = self.lista.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for _k, args in itens:
            self.lista.addWidget(_Cartao(*args))
        if not itens:
            m = QLabel(vazio)
            m.setObjectName("focoMut")
            m.setWordWrap(True)
            self.lista.addWidget(m)
        self.lista.addStretch()

    def _tenta(self, fn, *args):
        try:
            r = fn(*args)
        except ValueError as e:
            QMessageBox.warning(self, "Foco", str(e))
            r = None
        self.atualizar()
        return r

    def _escolher(self, tipo, id):
        self._tenta(self.ctx.foco.selecionar if tipo == "tarefa" else self.ctx.foco.selecionar_disciplina, id)

    def _modo(self, m):
        self._tenta(self.ctx.foco.definir_modo, m)

    # ================= ações da sessão =================
    def _acao_principal(self):
        a = self.ctx.foco.ativa()
        if a:
            self._pausar_retomar()
            return
        sel = self.ctx.foco.tarefa_selecionada()
        if sel and sel["status"] == "concluida" and QMessageBox.question(
                self, "Tarefa concluída", "Esta tarefa já está concluída. Registrar uma sessão mesmo assim?") \
                != QMessageBox.StandardButton.Yes:
            return
        if self._tenta(self.ctx.foco.iniciar) is not None:
            self.entrar_imersivo()

    def _acao_direita(self):
        a = self.ctx.foco.ativa()
        if a:
            self._reiniciar()
        elif self._tenta(self.ctx.foco.iniciar, self.ctx.foco.sugerir_pausa()) is not None:
            self.entrar_imersivo()

    def _pausar_retomar(self):
        a = self.ctx.foco.ativa()
        ev = self._tenta(self.ctx.foco.retomar if a and a["estado"] == "paused" else self.ctx.foco.pausar)
        if ev:
            self.concluiu(ev)

    def _reiniciar(self):
        if QMessageBox.question(self, "Reiniciar", "Zerar o tempo desta sessão e recomeçar?") == QMessageBox.StandardButton.Yes:
            self._tenta(self.ctx.foco.reiniciar)

    def _perguntar_final(self, estudado_s):
        """'salvar' | 'descartar' | None (voltar). Abaixo de 1 minuto só é possível descartar (o serviço não grava)."""
        if estudado_s < MIN_PARCIAL_S:
            r = QMessageBox.question(self, "Finalizar", f"Só {estudado_s} s estudados: menos de 1 minuto não é registrado.\n\n"
                                     "Descartar a sessão?")
            return "descartar" if r == QMessageBox.StandardButton.Yes else None
        cx = QMessageBox(self)
        cx.setWindowTitle("Finalizar sessão")
        cx.setText(f"Você estudou {duracao(estudado_s)} nesta sessão.\n\nSalvar esse tempo no histórico ou descartar a sessão?")
        salvar = cx.addButton("Salvar tempo", QMessageBox.ButtonRole.AcceptRole)
        descartar = cx.addButton("Descartar", QMessageBox.ButtonRole.DestructiveRole)
        cx.addButton("Voltar", QMessageBox.ButtonRole.RejectRole)
        cx.exec()
        return "salvar" if cx.clickedButton() is salvar else "descartar" if cx.clickedButton() is descartar else None

    def _confirmar_descarte(self, estudado_s):
        return QMessageBox.question(self, "Descartar sessão", f"Descartar a sessão? Os {duracao(estudado_s)} estudados "
                                    "NÃO serão registrados. Esta ação não pode ser desfeita.") == QMessageBox.StandardButton.Yes

    def _finalizar(self):
        f = self.ctx.foco
        a = f.ativa()
        if not a:
            return
        if a["tipo"] != "foco":  # pausas não entram no histórico
            self._tenta(f.cancelar)
            return
        escolha = self._perguntar_final(a["decorrido_s"])
        if escolha == "salvar":
            ev = self._tenta(f.finalizar)
            if ev:
                self._concluida_ate = time.monotonic() + SEGUNDOS_CONCLUIDA
                self.concluiu(ev)
        elif escolha == "descartar" and self._confirmar_descarte(a["decorrido_s"]):
            self._tenta(f.cancelar)

    def _config(self):
        d = DialogoFocoConfig(self.ctx.foco.config(), popup=True, parent=self)
        b = self.engrenagem
        d.move(b.mapToGlobal(QPoint(b.width() - d.sizeHint().width(), b.height() + 4)))
        if d.exec():
            self._tenta(lambda: self.ctx.foco.salvar_config(**d.valores()))

    def _manual(self):
        a = self.ctx.foco.ativa()
        _n, _d, _t, _dc, alvo, _av = self._alvo(a)
        if DialogoEstudoManual(self.ctx, alvo, self).exec():
            self.atualizar()

    # ================= fim de sessão =================
    def ao_concluir(self, ev):
        """Chamado pela janela principal quando uma sessão termina por conta própria (em qualquer aba)."""
        if ev["tipo"] == "foco":
            self._concluida_ate = time.monotonic() + SEGUNDOS_CONCLUIDA
        self.refrescar()  # sai do modo imersivo antes de perguntar qualquer coisa
        if self.isVisible():
            self.concluiu(ev)
        else:
            self.pendente = ev
        self.atualizar()

    def concluiu(self, ev):
        """O fim do timer NÃO conclui a tarefa: o usuário decide (lógica compartilhada com a Minha Semana)."""
        self.refrescar()
        perguntar_concluir(self, self.ctx, ev)
        self.atualizar()
