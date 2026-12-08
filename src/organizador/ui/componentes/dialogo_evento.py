from PySide6.QtCore import QDate, QTime, Slot
from PySide6.QtWidgets import (QCheckBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QMessageBox,
                               QTextEdit, QTimeEdit)

from organizador.ui.componentes.dialogo_tarefa import combo, disciplinas_para_selecao


class DialogoEvento(QDialog):
    """Criar/editar evento. Os dados voltam em `dados()` e são validados pelo CalendarioServico."""

    def __init__(self, ctx, evento=None, data=None):
        super().__init__()
        e = evento or {}
        self.setWindowTitle("Evento")
        self.setMinimumWidth(440)
        self.titulo = QLineEdit(e.get("titulo", ""))
        self.cat = combo([(c["nome"], c["chave"]) for c in ctx.calendario.categorias()], e.get("categoria", "outro"))
        self.data = QDateEdit(calendarPopup=True)
        self.data.setDate(QDate.fromString(e.get("data") or data or ctx.calendario.hoje().isoformat(), "yyyy-MM-dd"))
        self.com_ini, self.ini = self._hora("Definir horário de início", e.get("hora_inicio"), "09:00")
        self.com_fim, self.fim = self._hora("Definir horário de término", e.get("hora_fim"), "10:00")
        self.disc = combo(disciplinas_para_selecao(ctx, e.get("disciplina_id")), e.get("disciplina_id"), True)
        self.local = QLineEdit(e.get("local") or "")
        self.desc = QTextEdit(e.get("descricao") or "")
        self.desc.setFixedHeight(80)
        f = QFormLayout(self)
        for rot, w in (("Nome", self.titulo), ("Categoria", self.cat), ("Data", self.data), ("", self.com_ini),
                       ("Início", self.ini), ("", self.com_fim), ("Término", self.fim), ("Disciplina", self.disc),
                       ("Local", self.local), ("Descrição", self.desc)):
            f.addRow(rot, w)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    @staticmethod
    def _hora(rotulo, valor, padrao):
        chk, tm = QCheckBox(rotulo), QTimeEdit(QTime.fromString(valor or padrao, "HH:mm"))
        chk.setChecked(bool(valor))
        tm.setEnabled(bool(valor))
        chk.toggled.connect(tm.setEnabled)
        return chk, tm

    @Slot()

    def accept(self):
        if not self.titulo.text().strip():
            QMessageBox.warning(self, "Evento", "Informe o nome do evento.")
            return
        super().accept()

    def dados(self):
        return dict(titulo=self.titulo.text(), categoria=self.cat.currentData(), data=self.data.date().toString("yyyy-MM-dd"),
                    hora_inicio=self.ini.time().toString("HH:mm") if self.com_ini.isChecked() else None,
                    hora_fim=self.fim.time().toString("HH:mm") if self.com_fim.isChecked() else None,
                    disciplina_id=self.disc.currentData(), local=self.local.text(), descricao=self.desc.toPlainText())
