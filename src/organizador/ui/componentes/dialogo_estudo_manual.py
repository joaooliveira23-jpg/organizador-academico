import re
from datetime import date

from PySide6.QtCore import QDate, Slot
from PySide6.QtWidgets import (QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QSpinBox)

HORA = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def minutos_entre(ini, fim):
    """Minutos entre dois 'HH:MM' válidos, ou None se faltar/for inválido/não for crescente (a validação final é do serviço)."""
    if not (HORA.fullmatch(ini or "") and HORA.fullmatch(fim or "")):
        return None
    a, b = (int(ini[:2]) * 60 + int(ini[3:]), int(fim[:2]) * 60 + int(fim[3:]))
    return b - a if b > a else None


class DialogoEstudoManual(QDialog):
    """Registro de estudo feito fora do cronômetro. Grava pelo FocoServico (origem='manual'), no mesmo histórico das sessões.
    Com `sessao` (um registro MANUAL do histórico), o diálogo corrige esse registro em vez de criar outro: mesmas
    validações, mesmo id."""

    def __init__(self, ctx, alvo=None, parent=None, sessao=None):
        super().__init__(parent)
        self.ctx, self.sessao = ctx, sessao
        self.setWindowTitle("Corrigir registro manual" if sessao else "Registrar estudo manualmente")
        self.setMinimumWidth(420)
        f = QFormLayout(self)
        self.alvo = QComboBox()
        for t in ctx.foco.tarefas_disponiveis(incluir_concluidas=True):
            self.alvo.addItem(f"Tarefa · {t['titulo']}", ("tarefa", t["id"]))
        for d in ctx.disciplinas.listar_ativas():
            self.alvo.addItem(f"Disciplina · {d['nome']}", ("disciplina", d["id"]))
        if sessao:  # o alvo gravado continua escolhível mesmo se hoje não seria oferecido (concluída, arquivada...)
            alvo = (("tarefa", sessao["tarefa_id"]) if sessao["alvo"] == "tarefa" and sessao["tarefa_id"]
                    else ("disciplina", sessao["disciplina_id"]) if sessao["alvo"] == "disciplina" and sessao["disciplina_id"] else None)
            if alvo and self._indice(alvo) < 0:
                nome = (sessao.get("titulo_atual") or sessao["tarefa_titulo"]) if alvo[0] == "tarefa" else sessao.get("disciplina_atual")
                self.alvo.insertItem(0, f"{'Tarefa' if alvo[0] == 'tarefa' else 'Disciplina'} · {nome}", alvo)
        if alvo and self._indice(alvo) >= 0:
            self.alvo.setCurrentIndex(self._indice(alvo))
        self.data = QDateEdit(QDate.currentDate())
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.data.setMaximumDate(QDate.currentDate())
        self.inicio = QLineEdit(placeholderText="HH:MM (opcional)")
        self.fim = QLineEdit(placeholderText="HH:MM (opcional)")
        self.h, self.m = QSpinBox(), QSpinBox()
        self.h.setRange(0, 24)
        self.h.setSuffix(" h")
        self.m.setRange(0, 59)
        self.m.setSuffix(" min")
        self.m.setValue(30)
        self.dica = QLabel("Informe início e término e a duração é calculada; ou digite só a duração.")
        self.dica.setObjectName("mut")
        self.dica.setWordWrap(True)
        self.obs = QPlainTextEdit(placeholderText="Observações (opcional)")
        self.obs.setFixedHeight(70)
        f.addRow("Estudou em", self.alvo)
        f.addRow("Data", self.data)
        f.addRow("Início", self.inicio)
        f.addRow("Término", self.fim)
        f.addRow("Duração", self.h)
        f.addRow("", self.m)
        f.addRow(self.dica)
        f.addRow("Notas", self.obs)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Save).setText("Salvar")
        bb.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        bb.accepted.connect(self.salvar)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self.inicio.textChanged.connect(self._auto)
        self.fim.textChanged.connect(self._auto)
        self.alvo_vazio = self.alvo.count() == 0
        if sessao:
            self._preencher(sessao)

    def _preencher(self, s):
        self.data.setDate(QDate.fromString(s["data"], "yyyy-MM-dd"))
        if s["fim"]:  # com horário: início e término (a duração é recalculada por _auto)
            self.inicio.setText(s["inicio"][11:16])
            self.fim.setText(s["fim"][11:16])
        else:
            self.h.setValue(s["tempo_focado_s"] // 3600)
            self.m.setValue(s["tempo_focado_s"] % 3600 // 60)
        self.obs.setPlainText(s.get("observacoes") or "")

    def _indice(self, alvo):
        """Posição do alvo ('tarefa'|'disciplina', id) no combo. (findData não compara tuplas Python no PySide6.)"""
        alvo = tuple(alvo)
        return next((i for i in range(self.alvo.count()) if tuple(self.alvo.itemData(i) or ()) == alvo), -1)

    def _auto(self, *_):
        """Com início e término válidos, a duração é calculada e os campos de duração ficam travados."""
        mins = minutos_entre(self.inicio.text().strip(), self.fim.text().strip())
        self.h.setEnabled(mins is None)
        self.m.setEnabled(mins is None)
        if mins is not None:
            self.h.setValue(mins // 60 if mins <= 1440 else 24)
            self.m.setValue(mins % 60 if mins <= 1440 else 0)

    def duracao_s(self):
        return (self.h.value() * 60 + self.m.value()) * 60

    @Slot()

    def salvar(self):
        dado = self.alvo.currentData()
        if not dado:
            QMessageBox.warning(self, "Registro manual", "Cadastre uma tarefa ou disciplina primeiro.")
            return
        d = self.data.date()
        kw = {"tarefa_id": dado[1]} if dado[0] == "tarefa" else {"disciplina_id": dado[1]}
        ini, fim = self.inicio.text().strip(), self.fim.text().strip()
        dados = dict(data=date(d.year(), d.month(), d.day()).isoformat(), inicio=ini or None, fim=fim or None,
                     duracao_s=self.duracao_s(), observacoes=self.obs.toPlainText(), **kw)
        try:
            if self.sessao:
                self.ctx.foco.atualizar_manual(self.sessao["id"], **dados)
            else:
                self.ctx.foco.registrar_manual(**dados)
        except ValueError as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))
            return
        self.accept()
