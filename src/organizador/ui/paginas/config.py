from datetime import datetime

from PySide6.QtCore import QUrl, Qt, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout,
                               QWidget)

from organizador.config.caminhos import pasta_dados
from organizador.servicos import backup_servico as bk
from organizador.ui.componentes.base import CabecalhoTela, rotulo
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
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 24)
        v.setSpacing(16)

        v.addWidget(CabecalhoTela("config", "Configurações", "Backup e local dos seus dados."))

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

        for c in (bkp, dados):
            c.setMaximumWidth(820)
            v.addWidget(c)
        v.addStretch()

    def atualizar(self):
        u = _ultimo_backup(pasta_dados() / "backups")
        self.ultimo.setText(f"Último backup: {u:%d/%m/%Y às %H:%M}" if u else "Nenhum backup feito ainda.")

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
