"""Seletores reutilizados pelos formulários de disciplina e categoria: cor (paleta + personalizada + hex + pré-visualização)
e ícone (biblioteca pequena). Só widgets; as regras vêm de `disciplinas_visual` e do serviço."""
from PySide6.QtCore import QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QColorDialog, QGridLayout, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from organizador.servicos.cadastro_servico import cor_valida
from organizador.ui.componentes.base import QuadroIcone
from organizador.ui.componentes.icones import com_icone
from organizador.ui.tema import disciplinas_visual as V
from organizador.ui.tema.semana_visual import S


class AmostraCor(QAbstractButton):
    """Bolinha de cor clicável (desenhada): borda clara quando escolhida, realce ao passar o mouse e foco do teclado."""

    def __init__(self, cor, lado=28):
        super().__init__()
        self.cor, self.escolhida = cor, False
        self.setFixedSize(lado, lado)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip(cor)
        self.setAccessibleName(f"Cor {cor}")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def definir_escolhida(self, v):
        self.escolhida = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        destaque = self.escolhida or self.underMouse() or self.hasFocus()
        larg = 3 if destaque else 2
        borda = S["tx"] if self.escolhida else S["tx2"] if destaque else S["borda"]
        p.setPen(QPen(QColor(borda), larg))
        p.setBrush(QColor(self.cor))
        m = larg / 2 + 0.5
        p.drawEllipse(QRectF(self.rect()).adjusted(m, m, -m, -m))


class SeletorCor(QWidget):
    mudou = Signal(str)

    def __init__(self, cor=None):
        super().__init__()
        self._cor = (cor or V.PALETA[0]).upper()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.grade = QGridLayout()
        self.grade.setSpacing(6)
        self.bolas = {}
        for i, c in enumerate(V.PALETA):
            b = AmostraCor(c)
            b.clicked.connect(lambda _=False, c=c: self.definir(c))
            self.bolas[c] = b
            self.grade.addWidget(b, i // 6, i % 6)
        v.addLayout(self.grade)
        h = QHBoxLayout()
        h.setSpacing(8)
        self.previa = QuadroIcone(None, self._cor, 34, modo="bolha")
        self.hex = QLineEdit(self._cor)
        self.hex.setMaxLength(7)
        self.hex.setPlaceholderText("#RRGGBB")
        self.hex.setFixedWidth(100)
        self.hex.textChanged.connect(self._digitou)
        self.b_pers = QPushButton("Personalizada…")
        self.b_pers.clicked.connect(lambda _=False: self._escolher())
        h.addWidget(self.previa)
        h.addWidget(self.hex)
        h.addWidget(self.b_pers)
        h.addStretch()
        v.addLayout(h)
        self._pintar()

    def valor(self):
        return self._cor

    def hex_valido(self):
        return cor_valida(self.hex.text().strip())

    def definir(self, cor):
        cor = (cor or "").strip().upper()
        if cor_valida(cor):
            self._cor = cor
            if self.hex.text().upper() != cor:
                self.hex.setText(cor)
            self._pintar()
            self.mudou.emit(cor)

    @Slot(str)

    def _digitou(self, texto):
        t = texto.strip()
        if t and not t.startswith("#"):
            t = "#" + t
        if cor_valida(t):
            self.definir(t)

    def _escolher(self):
        c = QColorDialog.getColor(QColor(self._cor), self, "Cor da disciplina")
        if c.isValid():
            self.definir(c.name())

    def _pintar(self):
        self.previa.definir(cor=self._cor)
        for c, b in self.bolas.items():
            b.definir_escolhida(c == self._cor)

class SeletorIcone(QWidget):
    mudou = Signal(object)

    def __init__(self, chaves, atual=None, cor=None):
        super().__init__()
        self._chaves, self._atual, self._cor = tuple(chaves), (atual if atual in chaves else None), cor or S["acao"]
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(6)
        self.botoes = {}
        for i, k in enumerate((None,) + self._chaves):
            b = QPushButton("" if k else "Padrão")
            b.setCheckable(True)
            b.setProperty("variante", "chip")
            b.setAccessibleName(V.ICONES[k][1] if k else "Ícone padrão")
            b.setFixedHeight(34)
            b.setMinimumWidth(34 if k else 62)
            b.setToolTip(V.ICONES[k][1] if k else "Ícone padrão")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=k: self.definir(k))
            self.botoes[k] = b
            g.addWidget(b, i // 7, i % 7)
        self._pintar()

    def valor(self):
        return self._atual

    def definir(self, chave):
        if chave is None or chave in self._chaves:
            self._atual = chave
            self._pintar()
            self.mudou.emit(chave)

    def cor(self, cor):
        self._cor = cor
        self._pintar()

    def _pintar(self):
        for k, b in self.botoes.items():
            sel = k == self._atual
            b.setChecked(sel)
            if k:
                com_icone(b, V.icone(k), self._cor if sel else S["tx"], 18)
            # o ícone escolhido aparece na cor da disciplina (prévia); o realce do botão vem da folha (variante "chip")
