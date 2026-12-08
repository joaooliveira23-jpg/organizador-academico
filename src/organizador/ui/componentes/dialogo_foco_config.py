from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QSpinBox

from organizador.servicos.foco_servico import LIMITES

ROTULOS = {"foco_min": "Sessão de foco (min)", "pausa_curta_min": "Pausa curta (min)", "pausa_longa_min": "Pausa longa (min)",
           "sessoes_ate_longa": "Sessões até a pausa longa", "meta_diaria": "Meta diária (sessões)"}


class DialogoFocoConfig(QDialog):
    """Configurações do timer (valores guardados em FocoServico). Com popup=True vira um painel flutuante compacto
    que fecha ao clicar fora (usado na engrenagem da aba Foco); sem ele, é o diálogo comum da Minha Semana."""

    def __init__(self, cfg, popup=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configurar timer de foco")
        f = QFormLayout(self)
        self.spins = {}
        if popup:
            self.setObjectName("popover")
            self.setWindowFlags(Qt.WindowType.Popup)
            f.setContentsMargins(16, 14, 16, 12)
            titulo = QLabel("Configurações do timer")
            titulo.setObjectName("subtitulo")
            f.addRow(titulo)
        for k, rot in ROTULOS.items():
            sp = QSpinBox()
            sp.setRange(*LIMITES[k])
            sp.setValue(cfg[k])
            self.spins[k] = sp
            f.addRow(rot, sp)
        if popup:
            aviso = QLabel("Vale para as próximas sessões. A sessão em andamento e o histórico não mudam.")
            aviso.setObjectName("mut")
            aviso.setWordWrap(True)
            aviso.setMaximumWidth(300)
            f.addRow(aviso)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def valores(self):
        return {k: sp.value() for k, sp in self.spins.items()}
