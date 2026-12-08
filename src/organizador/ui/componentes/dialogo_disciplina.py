from PySide6.QtCore import Slot
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMessageBox, QTextEdit)

from organizador.ui.componentes.seletores_cadastro import SeletorCor, SeletorIcone
from organizador.ui.tema import disciplinas_visual as V


class DialogoDisciplina(QDialog):
    """Criar/editar disciplina. Devolve os dados em `dados()`; nome duplicado etc. é validado pelo CadastroServico."""

    def __init__(self, d=None, parent=None):
        super().__init__(parent)
        d = d or {}
        self.setWindowTitle("Editar disciplina" if d.get("id") else "Nova disciplina")
        self.setMinimumWidth(480)
        self.nome = QLineEdit(d.get("nome") or "")
        self.nome.setPlaceholderText("Ex.: Cálculo I")
        self.semestre = QLineEdit(d.get("periodo_letivo") or "")
        self.semestre.setPlaceholderText("Ex.: 2026.2 (opcional)")
        self.codigo = QLineEdit(d.get("codigo") or "")
        self.codigo.setPlaceholderText("Ex.: CAL101 (opcional)")
        self.professor = QLineEdit(d.get("professor") or "")
        self.professor.setPlaceholderText("Opcional")
        self.cor = SeletorCor(d.get("cor"))
        self.icone = SeletorIcone(V.ICONES_DISCIPLINA, d.get("icone"), self.cor.valor())
        self.cor.mudou.connect(self.icone.cor)
        self.desc = QTextEdit(d.get("descricao") or "")
        self.desc.setPlaceholderText("Opcional")
        self.desc.setFixedHeight(90)
        f = QFormLayout(self)
        for rot, w in (("Nome *", self.nome), ("Semestre", self.semestre), ("Código", self.codigo), ("Professor", self.professor),
                       ("Cor", self.cor), ("Ícone", self.icone), ("Descrição", self.desc)):
            f.addRow(rot, w)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    @Slot()

    def accept(self):
        if not self.nome.text().strip():
            QMessageBox.warning(self, "Disciplina", "Informe o nome da disciplina.")
            return
        if not self.cor.hex_valido():
            QMessageBox.warning(self, "Disciplina", "Cor inválida. Use o formato #RRGGBB ou escolha uma cor da paleta.")
            return
        super().accept()

    def dados(self):
        return dict(nome=self.nome.text(), periodo_letivo=self.semestre.text(), codigo=self.codigo.text(), professor=self.professor.text(),
                    cor=self.cor.valor(), icone=self.icone.valor(), descricao=self.desc.toPlainText())
