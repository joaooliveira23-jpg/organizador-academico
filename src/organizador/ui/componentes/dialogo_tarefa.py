from PySide6.QtCore import QDate, QTime, Slot
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout,
                               QLineEdit, QMessageBox, QSpinBox, QTextEdit, QTimeEdit)

STATUS = [("A fazer", "a_fazer"), ("Em andamento", "em_andamento"), ("Concluída", "concluida"), ("Cancelada", "cancelada")]
PRIO = [("Alta", "alta"), ("Média", "media"), ("Baixa", "baixa")]


def combo(itens, atual=None, vazio=False):
    c = QComboBox()
    if vazio:
        c.addItem("(nenhuma)", None)
    for nome, valor in itens:
        c.addItem(nome, valor)
    i = c.findData(atual)
    c.setCurrentIndex(max(i, 0))
    return c


def disciplinas_para_selecao(ctx, atual=None):
    """Disciplinas ativas para um NOVO vínculo. Se o item editado já pertence a uma disciplina arquivada, ela continua
    na lista (marcada) para a edição não apagar o vínculo existente."""
    itens = [(d["nome"], d["id"]) for d in ctx.disciplinas.listar_ativas()]
    if atual is not None and all(v != atual for _, v in itens):
        d = ctx.disciplinas.obter(atual)
        if d:
            itens.append((f"{d['nome']} (arquivada)", d["id"]))
    return itens


class DialogoTarefa(QDialog):
    def __init__(self, ctx, t=None):
        super().__init__()
        t = t or {}
        self.setWindowTitle("Tarefa")
        self.setMinimumWidth(460)
        self.titulo = QLineEdit(t.get("titulo", ""))
        self.desc = QTextEdit(t.get("descricao") or "")
        self.desc.setFixedHeight(80)
        self.com_prazo = QCheckBox("Definir prazo")
        self.prazo = QDateEdit(calendarPopup=True)
        self.prazo.setDate(QDate.fromString(t["prazo"], "yyyy-MM-dd") if t.get("prazo") else QDate.currentDate())
        self.com_prazo.setChecked(bool(t.get("prazo")))
        self.prazo.setEnabled(self.com_prazo.isChecked())
        self.com_prazo.toggled.connect(self.prazo.setEnabled)
        self.com_hora = QCheckBox("Definir horário")
        self.hora = QTimeEdit(QTime.fromString(t.get("hora") or "09:00", "HH:mm"))
        self.com_hora.setChecked(bool(t.get("hora")))
        self.hora.setEnabled(self.com_hora.isChecked())
        self.com_hora.toggled.connect(self.hora.setEnabled)
        self.prio = combo(PRIO, t.get("prioridade", "media"))
        self.status = combo(STATUS, t.get("status", "a_fazer"))
        self.disc = combo(disciplinas_para_selecao(ctx, t.get("disciplina_id")), t.get("disciplina_id"), True)
        self.cat = combo([(c["nome"], c["id"]) for c in ctx.categorias.listar()], t.get("categoria_id"), True)
        # Tipo = categoria do Calendário (prova, entrega...). Independe da "Categoria" de organização acima.
        self.tipo = combo([("Tarefa", "tarefa")] + [(c["nome"], c["chave"]) for c in ctx.calendario.categorias()], t.get("tipo", "tarefa"))
        self.tempo = QSpinBox()
        self.tempo.setRange(0, 6000)
        self.tempo.setSuffix(" min")
        self.tempo.setValue(t.get("tempo_estimado_min") or 0)
        f = QFormLayout(self)
        for rot, w in (("Título", self.titulo), ("Descrição", self.desc), ("", self.com_prazo), ("Prazo", self.prazo), ("", self.com_hora), ("Horário", self.hora),
                       ("Tipo (Calendário)", self.tipo), ("Prioridade", self.prio), ("Status", self.status), ("Disciplina", self.disc),
                       ("Categoria", self.cat), ("Tempo estimado", self.tempo)):
            f.addRow(rot, w)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    @Slot()

    def accept(self):
        if not self.titulo.text().strip():
            QMessageBox.warning(self, "Tarefa", "Informe o título da tarefa.")
            return
        super().accept()

    def dados(self):
        return dict(
            titulo=self.titulo.text(), descricao=self.desc.toPlainText().strip() or None,
            prazo=self.prazo.date().toString("yyyy-MM-dd") if self.com_prazo.isChecked() else None,
            hora=self.hora.time().toString("HH:mm") if self.com_hora.isChecked() else None,
            prioridade=self.prio.currentData(), status=self.status.currentData(),
            disciplina_id=self.disc.currentData(), tipo=self.tipo.currentData(), categoria_id=self.cat.currentData(),
            tempo_estimado_min=self.tempo.value() or None)
