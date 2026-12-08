from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from organizador.ui.tema.tema import C, mix

CENTRO = Qt.AlignmentFlag.AlignCenter


class Donut(QWidget):
    def __init__(self, mini=False):
        super().__init__()
        self.mini = mini
        self.setFixedSize(62, 62) if mini else self.setMinimumSize(150, 150)
        self.conc = self.total = 0

    def definir(self, conc, total):
        self.conc, self.total = conc, total
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        lado = max(min(self.width(), self.height()) - (8 if self.mini else 20), 40)
        esp = lado * (0.15 if self.mini else 0.11)
        r = QRectF((self.width() - lado) / 2 + esp / 2, (self.height() - lado) / 2 + esp / 2, lado - esp, lado - esp)

        def arco(cor, span):
            p.setPen(QPen(QColor(cor), esp))
            p.drawArc(r, 90 * 16, int(span * 16))

        arco(mix(C["sf"], C["verde"], 0.25), 360)  # trilho: verde apagado (o que ainda falta)
        if self.total and self.conc:
            arco(C["verde"], -360 * self.conc / self.total)  # progresso: concluídas
        pct = round(100 * self.conc / self.total) if self.total else None
        p.setPen(QColor(C["tx"]))
        p.setFont(QFont("Segoe UI", 10 if self.mini else max(int(lado / 6.5), 10), QFont.Weight.Bold))
        p.drawText(self.rect().adjusted(0, -8, 0, -8), CENTRO, f"{pct}%" if pct is not None else "—")
        if self.mini:
            return
        p.setPen(QColor(C["mut"]))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(self.rect().adjusted(0, int(lado / 4), 0, 0), CENTRO, "concluído" if pct is not None else "sem tarefas")
