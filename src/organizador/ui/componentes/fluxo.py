"""Layout em fluxo: itens lado a lado que passam para a linha de baixo quando falta largura."""
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout

LARGURA_MIN_ENCOLHER = 36


class FlowLayout(QLayout):
    """Distribui os itens em linhas e quebra para a seguinte quando falta largura (a largura mínima é a do MAIOR
    item, então nunca força a janela a crescer). Com encolher=True a largura mínima é pequena e cada item é limitado à
    largura disponível (etiquetas que cortam com "…"). Adaptado do exemplo oficial do Qt."""

    def __init__(self, parent=None, h=8, v=8, encolher=False):
        super().__init__(parent)
        self._itens, self._h, self._v, self._encolher = [], h, v, encolher
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._itens.append(item)

    def count(self):
        return len(self._itens)

    def itemAt(self, i):
        return self._itens[i] if 0 <= i < len(self._itens) else None

    def takeAt(self, i):
        return self._itens.pop(i) if 0 <= i < len(self._itens) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largura):
        return self._organiza(QRect(0, 0, largura, 0), True)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._organiza(r, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._itens:
            s = s.expandedTo(it.minimumSize())
        if self._encolher:
            s.setWidth(LARGURA_MIN_ENCOLHER)
        m = self.contentsMargins()
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _organiza(self, rect, so_medir):
        m = self.contentsMargins()
        ef = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, alt = ef.x(), ef.y(), 0
        for it in self._itens:
            t = it.sizeHint()
            if self._encolher:
                t.setWidth(min(t.width(), ef.width()))
            prox = x + t.width()
            if prox - 1 > ef.right() and alt > 0:  # o item inteiro precisa caber (antes podia vazar até `h` px)
                x, y, alt = ef.x(), y + alt + self._v, 0
                prox = x + t.width()
            if not so_medir:
                it.setGeometry(QRect(QPoint(x, y), t))
            x, alt = prox + self._h, max(alt, t.height())
        return y + alt - rect.y() + m.bottom()
