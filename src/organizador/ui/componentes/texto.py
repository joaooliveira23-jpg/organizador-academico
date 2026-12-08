"""Textos que se adaptam à largura disponível, em vez de empurrar o layout para fora da janela.

- RotuloElidido / BotaoElidido: uma linha; quando não cabe, corta com "…" e mostra o texto completo no tooltip.
  text() continua devolvendo o texto COMPLETO.
- TextoLimitado: quebra em até N linhas; a última termina em "…" se ainda sobrar texto.
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QTextLayout, QTextOption
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy, QWidget

LARGURA_MINIMA = 36  # abaixo disso nem o "…" com uma letra cabe


class _Elide:
    """Comportamento comum: guarda o texto completo e escreve no widget só o que cabe."""

    def _iniciar(self, texto, modo):
        self._cheio, self._modo, self._dica_propria = "", modo, ""
        self.setSizePolicy(QSizePolicy.Policy.Preferred, self.sizePolicy().verticalPolicy())
        self.setText(texto)

    def text(self):
        return self._cheio

    def setText(self, texto):
        self._cheio = texto or ""
        self._aplicar()
        self.updateGeometry()

    def setToolTip(self, dica):  # dica definida por quem usa tem prioridade sobre o texto completo automático
        self._dica_propria = dica
        self._base.setToolTip(self, dica)

    def _extra(self):
        """Largura que não é texto (padding, borda, margens do estilo)."""
        atual = self._base.text(self)
        return self._base.sizeHint(self).width() - self.fontMetrics().horizontalAdvance(atual)

    def _aplicar(self):
        if self.width() <= 1:  # ainda sem geometria: mostra tudo
            visivel = self._cheio
        else:
            disp = max(self.width() - self._extra(), 0)
            fm = self.fontMetrics()  # folga de 2 px: a largura real do texto é fracionária e o sizeHint é arredondado
            visivel = self._cheio if fm.horizontalAdvance(self._cheio) <= disp + 2 else fm.elidedText(self._cheio, self._modo, disp)
        self._base.setText(self, visivel)
        if not self._dica_propria:
            self._base.setToolTip(self, self._cheio if visivel != self._cheio else "")

    def resizeEvent(self, e):
        self._base.resizeEvent(self, e)
        self._aplicar()

    def sizeHint(self):
        s = self._base.sizeHint(self)
        fm = self.fontMetrics()
        return QSize(s.width() - fm.horizontalAdvance(self._base.text(self)) + fm.horizontalAdvance(self._cheio), s.height())

    def minimumSizeHint(self):
        s = self._base.minimumSizeHint(self)
        return QSize(min(self.sizeHint().width(), LARGURA_MINIMA + max(self._extra(), 0)), s.height())


class RotuloElidido(_Elide, QLabel):
    _base = QLabel

    def __init__(self, texto="", parent=None, modo=Qt.TextElideMode.ElideRight):
        QLabel.__init__(self, parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._iniciar(texto, modo)


class BotaoElidido(_Elide, QPushButton):
    _base = QPushButton

    def __init__(self, texto="", parent=None, modo=Qt.TextElideMode.ElideRight):
        QPushButton.__init__(self, parent)
        self._iniciar(texto, modo)


class TextoLimitado(QWidget):
    """Texto com quebra de linha limitado a `linhas`; a última linha termina em "…". Altura acompanha a largura."""

    def __init__(self, texto="", linhas=3, negrito=False, riscado=False, tamanho=13, cor=None, parent=None):
        super().__init__(parent)
        self._texto, self._linhas, self._cor = texto or "", max(1, linhas), cor
        # tamanho/peso pela folha de estilo única (papel da escala); riscado direto na fonte
        papel = {13: "compacto", 12: "apoio", 11: "legenda", 14: "corpo", 16: "secao"}.get(tamanho, "corpo")
        self.setProperty("papel", papel)
        self.setProperty("peso", "forte" if negrito else "normal")
        self._riscado = riscado
        sp = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setToolTip(self._texto)

    def text(self):
        return self._texto

    def setText(self, texto):
        self._texto = texto or ""
        self.setToolTip(self._texto)
        self.updateGeometry()
        self.update()

    def _quebrar(self, largura):
        """Linhas que cabem em `largura` (no máximo self._linhas; a última já elidida)."""
        fm = self.fontMetrics()
        if largura <= 0:
            return [self._texto]
        lay = QTextLayout(self._texto, self.font())
        op = QTextOption()
        op.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        lay.setTextOption(op)
        lay.beginLayout()
        linhas = []
        while True:
            ln = lay.createLine()
            if not ln.isValid():
                break
            ln.setLineWidth(largura)
            linhas.append((ln.textStart(), ln.textLength()))
        lay.endLayout()
        out = [self._texto[a:a + n].rstrip() for a, n in linhas[:self._linhas]]
        if len(linhas) > self._linhas:
            resto = self._texto[linhas[self._linhas - 1][0]:]
            out[-1] = fm.elidedText(resto, Qt.TextElideMode.ElideRight, largura)
        return out or [""]

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return len(self._quebrar(w)) * self.fontMetrics().lineSpacing()

    def sizeHint(self):
        fm = self.fontMetrics()
        larg = fm.horizontalAdvance(self._texto)
        return QSize(min(larg, 260), self.heightForWidth(min(larg, 260)))

    def minimumSizeHint(self):
        return QSize(LARGURA_MINIMA, self.fontMetrics().lineSpacing())

    def paintEvent(self, _):
        p = QPainter(self)
        f = QFont(self.font())
        f.setStrikeOut(self._riscado)
        p.setFont(f)
        p.setPen(QColor(self._cor) if self._cor else self.palette().color(self.foregroundRole()))
        fm = self.fontMetrics()
        y = fm.ascent()
        for ln in self._quebrar(self.width()):
            p.drawText(0, y, ln)
            y += fm.lineSpacing()
