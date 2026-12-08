"""Seletores de período da aba Estatísticas (no padrão das ilustrações aprovadas).

- `NavPeriodo`: setas para o anterior/próximo e as datas completas no meio ("23–29 nov 2026"). Visão geral e histórico.
- `ComboTipo`: Semana / Mês / Intervalo. "Intervalo" abre a escolha de datas.
- `ComboPeriodo`: lista os períodos do tipo atual ("Semana atual", "23–29 nov 2026"...) e "Escolher datas…".
  Detalhe: "Período atual" e "Comparar com".
As regras (o que é semana, rótulos, deslocamentos) vêm do EstatisticasServico.
"""
from datetime import date

from PySide6.QtCore import QDate, QSignalBlocker, Qt, Signal, Slot
from PySide6.QtWidgets import (QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QPushButton,
                               QWidget)

from organizador.servicos import estatisticas_servico as E
from organizador.ui.componentes.base import texto
from organizador.ui.componentes.icones import qicone
from organizador.ui.tema import estatisticas_visual as V
from organizador.ui.tema.paleta import P

N_OPCOES = 12  # semanas/meses oferecidos na lista (o período escolhido sempre aparece, mesmo se for mais antigo)
ESCOLHER = "__datas__"


def _qd(d: date) -> QDate:
    return QDate(d.year, d.month, d.day)


def _py(q: QDate) -> date:
    return date(q.year(), q.month(), q.day())


def dica(p, hoje):
    return f"{E.rotulo(p, hoje)} · {E.datas_completas(p)} ({E.dias(p)} dias)"


class DialogoIntervalo(QDialog):
    """Escolha de um intervalo personalizado (datas inclusivas)."""

    def __init__(self, p, titulo="Escolher intervalo", parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        f = QFormLayout(self)
        self.de, self.ate = QDateEdit(_qd(p.ini)), QDateEdit(_qd(p.fim))
        for w, nome in ((self.de, "De"), (self.ate, "Até")):
            w.setCalendarPopup(True)
            w.setDisplayFormat("dd/MM/yyyy")
            w.setAccessibleName(f"{nome} (inclusive)")
            f.addRow(nome, w)
        self.info = texto("", "apoio", tom="mut")
        f.addRow(self.info)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        bb.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self.de.dateChanged.connect(self._info)
        self.ate.dateChanged.connect(self._info)
        self._info()

    def _info(self, *_):
        p = self.periodo()
        self.info.setText(f"{E.dias(p)} dias, de {p.ini.strftime('%d/%m/%Y')} a {p.fim.strftime('%d/%m/%Y')}")

    def periodo(self):
        return E.intervalo(_py(self.de.date()), _py(self.ate.date()))


def escolher_intervalo(p, parent, titulo="Escolher intervalo"):
    d = DialogoIntervalo(p if p.tipo == "intervalo" else E.intervalo(p.ini, p.fim), titulo, parent)
    return d.periodo() if d.exec() else None


class NavPeriodo(QWidget):
    """setas e datas — as setas andam um período (semana, mês ou intervalo de mesma duração)."""
    mudou = Signal(object)

    def __init__(self, hoje_fn, nome="Período", parent=None):
        super().__init__(parent)
        self.hoje_fn, self.p = hoje_fn, E.semana(hoje_fn())
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.b_ant, self.b_prox = QPushButton(), QPushButton()
        for b, ic, dica_ in ((self.b_ant, "voltar", f"{nome} anterior"), (self.b_prox, "avancar", f"Próximo {nome.lower()}")):
            b.setIcon(qicone(ic, P["tx"], 16))
            b.setToolTip(dica_)
            b.setAccessibleName(dica_)
            b.setFixedSize(V.ALTURA_CONTROLE, V.ALTURA_CONTROLE)  # como as setas da Minha Semana
        self.rot = texto("", "corpo", peso="forte")
        self.rot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rot.setMinimumWidth(150)
        h.addWidget(self.b_ant)
        h.addWidget(self.rot)
        h.addWidget(self.b_prox)
        self.b_ant.clicked.connect(lambda: self.definir(E.deslocar(self.p, -1), True))
        self.b_prox.clicked.connect(lambda: self.definir(E.deslocar(self.p, 1), True))

    def definir(self, p, emitir=False):
        self.p = p
        h = self.hoje_fn()
        self.rot.setText(E.datas_seletor(p))
        self.rot.setToolTip(dica(p, h))
        self.setAccessibleDescription(dica(p, h))
        self.b_prox.setEnabled(E.deslocar(p, 1).ini <= h)
        if emitir:
            self.mudou.emit(p)


class ComboTipo(QComboBox):
    """Semana / Mês / Intervalo. Ao escolher Intervalo, pede as datas (cancelar volta ao tipo anterior)."""
    mudou = Signal(object)

    def __init__(self, hoje_fn, parent=None):
        super().__init__(parent)
        self.hoje_fn, self.p = hoje_fn, E.semana(hoje_fn())
        for k, rot in E.TIPOS.items():
            self.addItem(rot, k)
        self.setAccessibleName("Tipo de período")
        self.setToolTip("Tipo de período")
        self.setMinimumHeight(V.ALTURA_CONTROLE)
        self.setMinimumWidth(124)
        self.activated.connect(self._escolheu)

    def definir(self, p):
        self.p = p
        with QSignalBlocker(self):
            self.setCurrentIndex(self.findData(p.tipo))

    @Slot(int)
    def _escolheu(self, i):
        k = self.itemData(i)
        h = self.hoje_fn()
        ref = h if self.p.ini <= h <= self.p.fim else self.p.ini
        if k == "intervalo":
            novo = escolher_intervalo(E.intervalo(self.p.ini, min(self.p.fim, max(h, self.p.ini))), self)
            if novo is None:
                self.definir(self.p)
                return
        elif k == self.p.tipo:
            return
        else:
            novo = E.semana(ref) if k == "semana" else E.mes(ref)
        self.p = novo
        self.mudou.emit(novo)


class ComboPeriodo(QComboBox):
    """Lista de períodos do tipo atual com as datas completas, mais "Escolher datas…" (intervalo personalizado)."""
    mudou = Signal(object)

    def __init__(self, hoje_fn, nome, parent=None):
        super().__init__(parent)
        self.hoje_fn, self.nome, self.p = hoje_fn, nome, E.semana(hoje_fn())
        self.setAccessibleName(nome)
        self.setMinimumHeight(V.ALTURA_CONTROLE)
        self.setMinimumWidth(190)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.activated.connect(self._escolheu)

    def definir(self, p, sugestao=None):
        self.p = p
        h = self.hoje_fn()
        opcoes = []
        if p.tipo in ("semana", "mes"):
            base = E.semana(h) if p.tipo == "semana" else E.mes(h)
            opcoes = [E.deslocar(base, -i) for i in range(N_OPCOES)]
        if sugestao and sugestao not in opcoes:
            opcoes.insert(0, sugestao)
        if p not in opcoes:
            opcoes.insert(0, p)
        self._opcoes = opcoes  # períodos ficam numa lista Python (o QVariant não preserva a namedtuple)
        with QSignalBlocker(self):
            self.clear()
            for i, o in enumerate(opcoes):  # semana em curso = "Semana atual" (escolhível também em "Comparar com")
                self.addItem(E.rotulo_seletor(o, h), i)
                self.setItemData(self.count() - 1, dica(o, h), Qt.ItemDataRole.ToolTipRole)
            self.addItem("Escolher datas…", ESCOLHER)
            self.setCurrentIndex(opcoes.index(p))
        self.setToolTip(f"{self.nome}: {dica(p, h)}")

    @Slot(int)
    def _escolheu(self, i):
        dado = self.itemData(i)
        if dado == ESCOLHER:
            novo = escolher_intervalo(self.p, self, self.nome)
            if novo is None:
                self.definir(self.p)
                return
        else:
            novo = self._opcoes[dado]
        if novo != self.p:
            self.p = novo
            self.mudou.emit(novo)
