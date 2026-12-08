import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from organizador.ui.tema.foco_visual import F


class CronometroCircular(QWidget):
    """Anel do cronômetro desenhado com QPainter. Só DESENHA o que recebe de `definir`: o tempo vem sempre do FocoServico.
    progresso: 0..1 (Pomodoro = decorrido/planejado, real) ou None (modo livre: anel cheio + arco girando, sem % falso)."""

    def __init__(self, imersivo=False, parent=None):
        super().__init__(parent)
        self.imersivo = imersivo
        self.texto, self.rotulo, self.cor, self.progresso = "25:00", "Foco", F["ciano_lum"], 0.0
        self.ciclo, self.girando = None, False  # ciclo = {"atual","total","feitas"} só no Pomodoro
        lado = 450 if imersivo else 340
        self.setMinimumSize(lado, lado)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def definir(self, texto, rotulo, cor, progresso, ciclo=None, girando=False):
        novo = (texto, rotulo, cor, progresso, ciclo, girando)
        if novo == (self.texto, self.rotulo, self.cor, self.progresso, self.ciclo, self.girando):
            return
        self.texto, self.rotulo, self.cor, self.progresso, self.ciclo, self.girando = novo
        self.update()

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(*(520, 520) if self.imersivo else (400, 400))

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        lado = min(self.width(), self.height())
        esp = max(10, lado * (0.03 if self.imersivo else 0.035))
        raio = QRectF((self.width() - lado) / 2 + esp * 1.6, (self.height() - lado) / 2 + esp * 1.6,
                      lado - esp * 3.2, lado - esp * 3.2)
        cor = QColor(self.cor)
        # brilho suave atrás do anel
        for i, a in ((3, 18), (2, 28), (1, 40)):
            halo = QColor(cor)
            halo.setAlpha(a)
            p.setPen(QPen(halo, esp + i * 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            if self.progresso is None:
                p.drawEllipse(raio)
            elif self.progresso > 0:
                p.drawArc(raio, 90 * 16, int(-360 * 16 * self.progresso))
        p.setPen(QPen(QColor(F["trilho"]), esp))
        p.drawEllipse(raio)
        p.setPen(QPen(cor, esp, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if self.progresso is None:  # livre: anel contínuo; o arco claro girando indica que o tempo corre
            fraco = QColor(cor)
            fraco.setAlpha(110)
            p.setPen(QPen(fraco, esp))
            p.drawEllipse(raio)
            if self.girando:
                p.setPen(QPen(cor, esp, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                ang = int(-(time.monotonic() * 90 % 360) * 16)
                p.drawArc(raio, ang, 70 * 16)
        elif self.progresso > 0:
            p.drawArc(raio, 90 * 16, int(-360 * 16 * min(1.0, self.progresso)))
        # textos
        cx, cy = self.width() / 2, self.height() / 2
        grande = lado * (0.2 if self.imersivo else 0.19)
        fonte = QFont(self.font())
        fonte.setBold(True)
        fonte.setPixelSize(max(24, int(grande * (0.78 if len(self.texto) > 5 else 1.0))))
        p.setFont(fonte)
        p.setPen(QColor(F["tx"]))
        p.drawText(QRectF(cx - lado / 2, cy - grande * 0.75, lado, grande * 1.4), Qt.AlignmentFlag.AlignCenter, self.texto)
        f2 = QFont(self.font())
        f2.setPixelSize(max(13, int(lado * 0.045)))
        f2.setBold(True)
        p.setFont(f2)
        p.setPen(cor)
        p.drawText(QRectF(cx - lado / 2, cy + grande * 0.55, lado, lado * 0.08), Qt.AlignmentFlag.AlignCenter, self.rotulo)
        if self.ciclo:  # "Sessão 1 de 4" + pontos (só Pomodoro)
            total = self.ciclo["total"]
            pw, ph = lado * 0.3, lado * 0.075
            y = cy + lado * 0.27
            pill = QRectF(cx - pw / 2, y, pw, ph)
            p.setPen(QPen(QColor(F["borda"]), 1))
            p.setBrush(QColor(F["sec"]))
            p.drawRoundedRect(pill, ph / 2, ph / 2)
            f3 = QFont(self.font())
            f3.setPixelSize(max(11, int(lado * 0.034)))
            p.setFont(f3)
            p.setPen(QColor(F["tx2"]))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, f"Sessão {self.ciclo['atual']} de {total}")
            r, gap = max(3.5, lado * 0.009), max(12, lado * 0.03)
            x0 = cx - (total - 1) * gap / 2
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(total):
                feita = i < self.ciclo["feitas"]
                atual = i == self.ciclo["feitas"]
                p.setBrush(QColor(F["verde"]) if feita else cor if atual else QColor(F["borda"]))
                p.drawEllipse(QRectF(x0 + i * gap - r, y + ph + gap * 0.7 - r, 2 * r, 2 * r))
        p.end()
