from PySide6.QtCore import QDate
from PySide6.QtWidgets import QDateEdit, QDialog, QDialogButtonBox, QFormLayout


class DialogoData(QDialog):
    def __init__(self, titulo="Reprogramar tarefa"):
        super().__init__()
        self.setWindowTitle(titulo)
        self.campo = QDateEdit(calendarPopup=True)
        self.campo.setDate(QDate.currentDate())
        f = QFormLayout(self)
        f.addRow("Nova data", self.campo)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def data(self):
        return self.campo.date().toString("yyyy-MM-dd")
