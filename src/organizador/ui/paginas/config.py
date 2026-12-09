from datetime import datetime

from PySide6.QtCore import QUrl, Qt, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLineEdit, QMessageBox, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from organizador.config.caminhos import pasta_dados
from organizador.grupo.config import ConfigInvalida
from organizador.servicos import backup_servico as bk
from organizador.ui.componentes.base import CabecalhoTela, marcar, rotulo
from organizador.ui.componentes.segundo_plano import executar
from organizador.ui.componentes.texto import RotuloElidido
from organizador.ui.componentes.icones import quadro as _quadro
from organizador.ui.tema.paleta import P


def _cartao(icone, titulo, texto):
    """Cartão de seção no mesmo estilo das outras telas: ícone, título, explicação e uma área para ações."""
    f = QFrame()
    f.setProperty("sup", "painel")
    v = QVBoxLayout(f)
    v.setContentsMargins(18, 16, 18, 16)
    v.setSpacing(12)
    cab = QHBoxLayout()
    cab.setSpacing(12)
    cab.addWidget(_quadro(icone, P["acao"], 36), 0, Qt.AlignmentFlag.AlignTop)
    col = QVBoxLayout()
    col.setSpacing(2)
    t = rotulo(titulo, "secao")
    d = rotulo(texto, "compacto", "mut", quebra=True)
    col.addWidget(t)
    col.addWidget(d)
    cab.addLayout(col, 1)
    v.addLayout(cab)
    return f, v


def coluna_limitada(*cartoes, largura=820, espaco=16):
    """Cartões empilhados numa coluna de largura máxima, à esquerda. A coluna fica dentro de uma linha horizontal para
    que a altura dos textos com quebra seja calculada na largura REAL do cartão (com a largura máxima posta em cada
    cartão de uma coluna larga, o Qt reservava uma linha só e cortava o resto em janelas largas)."""
    coluna = QWidget()
    coluna.setMaximumWidth(largura)
    coluna.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    vc = QVBoxLayout(coluna)
    vc.setContentsMargins(0, 0, 0, 0)
    vc.setSpacing(espaco)
    for c in cartoes:
        vc.addWidget(c)
    linha = QHBoxLayout()
    linha.setContentsMargins(0, 0, 0, 0)
    linha.addWidget(coluna, 1)
    linha.addStretch(0)
    return linha


def _ultimo_backup(pasta):
    """Data do backup mais recente na pasta padrão (arquivos organizador-AAAAMMDD-HHMMSS.db), ou None."""
    datas = []
    for arq in pasta.glob("organizador-*.db"):
        try:
            datas.append(datetime.strptime(arq.stem[len("organizador-"):], "%Y%m%d-%H%M%S"))
        except ValueError:
            continue
    return max(datas) if datas else None


class PaginaConfig(QWidget):
    def __init__(self, ctx, recarregar):
        super().__init__()
        self.setObjectName("pagina")
        self.ctx, self.recarregar = ctx, recarregar
        externo = QVBoxLayout(self)  # a página rola quando a janela é baixa (ex.: 900×600)
        externo.setContentsMargins(0, 0, 0, 0)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        conteudo = QWidget()
        rolagem.setWidget(conteudo)
        externo.addWidget(rolagem)
        v = QVBoxLayout(conteudo)
        v.setContentsMargins(24, 20, 24, 24)
        v.setSpacing(16)

        v.addWidget(CabecalhoTela("config", "Configurações", "Backup, local dos seus dados e Estudos em Grupo."))

        bkp, vb = _cartao("backup", "Backup", "Uma cópia completa de tarefas, disciplinas, eventos e sessões de foco. "
                                          "Restaurar substitui os dados atuais (antes, uma cópia deles é guardada).")
        self.ultimo = rotulo("", "compacto", "mut")
        vb.addWidget(self.ultimo)
        acoes = QHBoxLayout()
        acoes.setSpacing(8)
        for txt, fn, principal in (("Fazer backup agora", self._backup, True), ("Salvar em outra pasta…", self._backup_em, False),
                                   ("Restaurar backup…", self._restaurar, False)):
            b = QPushButton(txt)
            b.setMinimumHeight(36)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if principal:
                b.setObjectName("principal")
            b.clicked.connect(fn)
            acoes.addWidget(b)
        acoes.addStretch()
        vb.addLayout(acoes)

        dados, vd = _cartao("pasta", "Local dos dados", "Tudo fica neste computador, num único arquivo de banco de dados.")
        linha = QHBoxLayout()
        linha.setSpacing(8)
        caminho = RotuloElidido(str(pasta_dados()), modo=Qt.TextElideMode.ElideMiddle)
        caminho.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        caminho.setObjectName("caminho")
        caminho.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        abrir = QPushButton("Abrir pasta")
        abrir.setMinimumHeight(36)
        abrir.setCursor(Qt.CursorShape.PointingHandCursor)
        abrir.clicked.connect(self._abrir)
        linha.addWidget(caminho, 1)
        linha.addWidget(abrir)
        vd.addLayout(linha)

        grupo, vg = _cartao("grupo", "Estudos em Grupo",
                            "Módulo opcional para estudar com colegas. Desligado, nada é enviado pela internet. "
                            "O endereço e a chave pública ficam no painel do Supabase, em Project Settings > API Keys.")
        self.g_ligado = QCheckBox("Ativar Estudos em Grupo")
        self.g_ligado.toggled.connect(self._alternar_grupo)
        vg.addWidget(self.g_ligado)
        self.g_url = QLineEdit()
        self.g_url.setPlaceholderText("https://seu-projeto.supabase.co")
        self.g_url.setAccessibleName("Endereço do projeto Supabase")
        self.g_chave = QLineEdit()
        self.g_chave.setPlaceholderText("sb_publishable_…")
        self.g_chave.setAccessibleName("Chave pública do projeto Supabase")
        for rot, campo in (("Endereço do projeto", self.g_url), ("Chave pública (publishable)", self.g_chave)):
            campo.setMinimumHeight(36)
            r = rotulo(rot, "apoio", "mut")
            r.setBuddy(campo)
            vg.addWidget(r)
            vg.addWidget(campo)
        vg.addWidget(rotulo("Nunca cole aqui a chave secreta (sb_secret_… ou service_role): ela daria controle total "
                            "do banco a quem abrisse o programa. O app recusa essa chave.", "apoio", "mut", quebra=True))
        linha_g = QHBoxLayout()
        self.g_salvar = QPushButton("Salvar servidor")
        self.g_salvar.setMinimumHeight(36)
        self.g_salvar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.g_salvar.clicked.connect(self._salvar_servidor)
        self.g_status = rotulo("", "compacto", "mut", quebra=True)
        linha_g.addWidget(self.g_salvar)
        linha_g.addWidget(self.g_status, 1)
        vg.addLayout(linha_g)

        v.addLayout(coluna_limitada(bkp, dados, grupo))
        v.addStretch()

    def atualizar(self):
        u = _ultimo_backup(pasta_dados() / "backups")
        self.ultimo.setText(f"Último backup: {u:%d/%m/%Y às %H:%M}" if u else "Nenhum backup feito ainda.")
        cfg = self.ctx.grupo_config
        self.g_ligado.blockSignals(True)
        self.g_ligado.setChecked(cfg.ligado())
        self.g_ligado.blockSignals(False)
        srv = cfg.servidor()
        if srv and not self.g_url.hasFocus() and not self.g_chave.hasFocus():
            self.g_url.setText(srv[0])
            self.g_chave.setText(srv[1])
        for w in (self.g_url, self.g_chave, self.g_salvar):
            w.setEnabled(cfg.ligado())
        if not cfg.ligado():
            self._status_grupo("Desligado.")
        elif srv is None:
            self._status_grupo("Falta informar o servidor.")
        else:
            self._status_grupo("Servidor configurado.")

    def _status_grupo(self, texto, tom="mut"):
        self.g_status.setText(texto)
        marcar(self.g_status, tom=tom)

    def _alternar_grupo(self, on):
        cfg = self.ctx.grupo_config
        if on:
            cfg.definir_ligado(True)
        else:
            conectado = cfg.servidor() is not None and self.ctx.conta_grupo().estado() == "conectado"
            if conectado and QMessageBox.question(
                    self, "Estudos em Grupo", "Desligar sai da sua conta neste computador (a conta continua existindo "
                                              "no servidor). Continuar?") != QMessageBox.StandardButton.Yes:
                self.g_ligado.blockSignals(True)
                self.g_ligado.setChecked(True)
                self.g_ligado.blockSignals(False)
                return
            cfg.definir_ligado(False)
            if cfg.servidor() is not None:
                conta = self.ctx.conta_grupo()
                executar(conta.sair, None, None)  # avisa o servidor em segundo plano; o token local já some
        self.ctx.eventos.emitir("grupo_alterado")
        self.atualizar()

    def _salvar_servidor(self):
        cfg = self.ctx.grupo_config
        try:
            novo = cfg.definir_servidor(self.g_url.text(), self.g_chave.text())
        except ConfigInvalida as e:
            self._status_grupo(str(e), "perigo")
            return
        self.g_url.setText(novo[0])
        self.g_chave.setText(novo[1])
        self.ctx.eventos.emitir("grupo_alterado")
        self._status_grupo("Servidor salvo. Abra Estudos em Grupo para entrar ou criar sua conta.", "ok")

    def _feito(self, arq):
        self.atualizar()
        QMessageBox.information(self, "Backup", f"Backup salvo em:\n{arq}")

    def _backup(self):
        self._feito(bk.fazer_backup(self.ctx.conn, pasta_dados() / "backups"))

    def _backup_em(self):
        p = QFileDialog.getExistingDirectory(self, "Escolha a pasta do backup")
        if p:
            self._feito(bk.fazer_backup(self.ctx.conn, p))

    def _restaurar(self):
        arq, _ = QFileDialog.getOpenFileName(self, "Escolher backup", str(pasta_dados() / "backups"), "Banco (*.db)")
        if not arq or QMessageBox.question(
                self, "Restaurar", "Isso substitui os dados atuais pelos do backup. Uma cópia dos dados atuais "
                                   "será guardada antes. Continuar?") != QMessageBox.StandardButton.Yes:
            return
        self.ctx.fechar()
        try:
            seg = bk.restaurar(arq, self.ctx.caminho, pasta_dados() / "backups")
            QMessageBox.information(self, "Restaurar", f"Backup restaurado.\nCópia anterior: {seg}")
        except ValueError as e:
            QMessageBox.warning(self, "Restaurar", str(e))
        finally:
            self.ctx.abrir()
            self.recarregar()

    @Slot()

    def _abrir(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta_dados())))
