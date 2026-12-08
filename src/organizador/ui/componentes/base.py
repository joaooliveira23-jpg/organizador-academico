"""Componentes visuais únicos do app.

- `texto()`: QLabel com papel (tamanho/peso da escala) e tom (cor da paleta) definidos por PROPRIEDADES; a aparência
  vem da folha de estilo única (tema/estilo.py), não de setStyleSheet no widget.
- `Pilula`, `QuadroIcone`, `CartaoCor`: elementos cuja cor vem dos DADOS (cor da disciplina, da categoria, da
  prioridade). Em vez de montar uma folha de estilo por widget (lento e espalhado), eles se desenham sozinhos.
- `CabecalhoTela`: o cabeçalho padrão de todas as telas (ícone, título, subtítulo e ações à direita).
"""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from organizador.ui.componentes.icones import pixmap
from organizador.ui.componentes.texto import RotuloElidido
from organizador.ui.tema.escala import ESPACO, RAIO
from organizador.ui.tema.paleta import P

_TOM_DE_COR = {}  # cor da paleta -> nome do tom (para quem recebe uma cor e quer o tom correspondente)
for _nome, _chave in (("mut", "tx2"), ("fraco", "tx3"), ("acao", "acao"), ("ok", "ok"), ("perigo", "perigo"),
                      ("alerta", "alerta"), ("ambar", "ambar"), ("roxo", "roxo"), ("normal", "tx"), ("hoje", "hoje")):
    _TOM_DE_COR.setdefault(P[_chave].upper(), _nome)


def tom_de(cor):
    """Nome do tom da paleta para uma cor (ou None se a cor não for da paleta)."""
    return _TOM_DE_COR.get(str(cor).upper())


def repolir(w):
    """Reaplica a folha de estilo depois de mudar uma propriedade usada em seletor (papel, tom, estado...)."""
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


def marcar(w, **props):
    """Define propriedades usadas pela folha de estilo e repolha se o widget já estiver polido."""
    for k, v in props.items():
        w.setProperty(k, v)
    if w.testAttribute(Qt.WidgetAttribute.WA_WState_Polished):
        repolir(w)
    return w


def texto(conteudo="", papel="corpo", tom=None, peso=None, elidir=False, quebra=False, riscado=False, parent=None):
    """Rótulo com papel da escala (titulo, secao, corpo, compacto, apoio, legenda...) e tom da paleta (mut, fraco,
    acao, ok, perigo, alerta, ambar, roxo). `peso`: 'forte' | 'medio'. `elidir`: uma linha cortando com '…'."""
    l = RotuloElidido(conteudo, parent) if elidir else QLabel(conteudo, parent)
    if quebra:
        l.setWordWrap(True)
    l.setProperty("papel", papel)
    if tom:
        l.setProperty("tom", tom)
    if peso:
        l.setProperty("peso", peso)
    if riscado:
        l.setProperty("riscado", True)
    return l


def _rgba(cor, alfa):
    c = QColor(cor)
    c.setAlpha(alfa)
    return c


class Pilula(QWidget):
    """Etiqueta arredondada na cor dada (prioridade, status, disciplina). Desenhada, sem folha de estilo.
    Encolhe cortando o texto com '…' quando falta espaço; `clicavel=True` emite `clicado` (chip removível)."""
    clicado = Signal()

    def __init__(self, conteudo, cor, altura=22, icone=None, papel="legenda", forte=True, alfa_fundo=38, alfa_borda=110,
                 clicavel=False, icone_fim=None, parent=None):
        super().__init__(parent)
        self._txt, self._cor, self._alt, self._ic, self._ic_fim = conteudo, cor, altura, icone, icone_fim
        self._af, self._ab = alfa_fundo, alfa_borda
        # tamanho e peso vêm da folha de estilo única (a regra global de fonte sobrepõe setFont)
        self.setProperty("papel", papel)
        self.setProperty("peso", "medio" if forte else "normal")
        self.setFixedHeight(altura)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        if clicavel:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._clicavel = clicavel
        self.setAccessibleName(conteudo)

    def text(self):
        return self._txt

    def definir(self, conteudo=None, cor=None):
        if conteudo is not None:
            self._txt = conteudo
            self.setAccessibleName(conteudo)
        if cor is not None:
            self._cor = cor
        self.updateGeometry()
        self.update()

    def _tam_icone(self):
        return max(10, self._alt - 10)

    def _extra(self):
        pad = ESPACO["s"] + 1
        ic = (self._tam_icone() + ESPACO["xs"]) if self._ic else 0
        ic_fim = (self._tam_icone() + ESPACO["xs"]) if self._ic_fim else 0
        return 2 * pad + ic + ic_fim

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self._txt) + self._extra() + 2, self._alt)

    def minimumSizeHint(self):
        return QSize(min(self.sizeHint().width(), self._extra() + 18), self._alt)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        raio = r.height() / 2
        p.setPen(QPen(_rgba(self._cor, self._ab), 1))
        p.setBrush(_rgba(self._cor, self._af))
        p.drawRoundedRect(r, raio, raio)
        if self.hasFocus():
            p.setPen(QPen(QColor(P["acao"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), raio, raio)
        x = ESPACO["s"] + 1
        ti = self._tam_icone()
        if self._ic:
            p.drawPixmap(int(x), int((self.height() - ti) / 2), pixmap(self._ic, self._cor, ti))
            x += ti + ESPACO["xs"]
        fim = self.width() - ESPACO["s"] - 1
        if self._ic_fim:
            p.drawPixmap(int(fim - ti), int((self.height() - ti) / 2), pixmap(self._ic_fim, self._cor, ti))
            fim -= ti + ESPACO["xs"]
        p.setPen(QColor(self._cor))
        p.setFont(self.font())
        visivel = self.fontMetrics().elidedText(self._txt, Qt.TextElideMode.ElideRight, int(max(fim - x, 0)) + 2)
        p.drawText(QRectF(x, 0, max(fim - x, 0) + 2, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, visivel)

    def resizeEvent(self, e):  # texto cortado ganha o texto completo no tooltip (sem apagar um tooltip definido por quem usa)
        super().resizeEvent(e)
        cortado = self.width() < self.sizeHint().width()
        if cortado and not self.toolTip():
            self.setToolTip(self._txt)

    def mousePressEvent(self, e):
        if self._clicavel and e.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit()

    def keyPressEvent(self, e):
        if self._clicavel and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicado.emit()
        else:
            super().keyPressEvent(e)


class QuadroIcone(QWidget):
    """Ícone dentro de um quadrado arredondado. Modos: 'tinta' (fundo translúcido na cor, ícone na cor),
    'solido' (fundo na cor, ícone escuro) e 'bolha' (círculo cheio na cor, sem ícone: amostra de cor)."""

    def __init__(self, chave, cor, lado=38, raio=None, modo="tinta", alfa=34, parent=None):
        super().__init__(parent)
        self._ch, self._cor, self._modo, self._alfa = chave, cor, modo, alfa
        self._raio = raio if raio is not None else max(lado // 4, RAIO["s"])
        self.setFixedSize(lado, lado)

    def definir(self, chave=None, cor=None, modo=None):
        if chave is not None:
            self._ch = chave
        if cor is not None:
            self._cor = cor
        if modo is not None:
            self._modo = modo
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        if self._modo == "bolha":
            p.setPen(QPen(_rgba("#FFFFFF", 70), 2))
            p.setBrush(QColor(self._cor))
            p.drawEllipse(r.adjusted(1, 1, -1, -1))
            return
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._cor) if self._modo == "solido" else _rgba(self._cor, self._alfa))
        p.drawRoundedRect(r, self._raio, self._raio)
        if self._ch:
            t = max(12, round(self.width() * 0.5))
            cor_ic = P["sobre_acao"] if self._modo == "solido" else self._cor
            p.drawPixmap(int((self.width() - t) / 2), int((self.height() - t) / 2), pixmap(self._ch, cor_ic, t))


class CartaoCor(QWidget):
    """Superfície de cartão desenhada: fundo, borda, raio e uma barra lateral opcional na cor dos DADOS (disciplina,
    categoria). Estados: `selecionado` e realce ao passar o mouse. Os filhos ficam no layout normalmente."""

    def __init__(self, fundo=None, borda=None, barra=None, larg_barra=3, raio=None, realce=None, focavel=False, parent=None):
        super().__init__(parent)
        if focavel:  # cartão clicável: alcançável pelo Tab e ativado com Espaço/Enter (como um clique)
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._fundo, self._borda = fundo or P["cartao"], borda or P["borda"]
        self._barra, self._lb, self._raio, self._realce = barra, larg_barra, raio if raio is not None else RAIO["m"], realce
        self._sel, self._hover = False, False
        self._fundo_sel, self._borda_sel = None, None
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, realce is not None)

    def definir(self, fundo=None, borda=None, barra=None):
        if fundo is not None:
            self._fundo = fundo
        if borda is not None:
            self._borda = borda
        if barra is not None:
            self._barra = barra
        self.update()

    def estilo_selecao(self, fundo, borda):
        self._fundo_sel, self._borda_sel = fundo, borda

    def definir_selecionado(self, v):
        if v != self._sel:
            self._sel = v
            self.update()

    def keyPressEvent(self, e):
        if self.focusPolicy() != Qt.FocusPolicy.NoFocus and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            centro = QPointF(self.width() / 2, self.height() / 2)
            self.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, centro, self.mapToGlobal(centro),
                                             Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, e.modifiers()))
            return
        super().keyPressEvent(e)

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        fundo, borda = self._fundo, self._borda
        if self._sel and self._fundo_sel:
            fundo, borda = self._fundo_sel, self._borda_sel
        elif self._hover and self._realce:
            borda = self._realce
        caminho = QPainterPath()
        caminho.addRoundedRect(r, self._raio, self._raio)
        p.fillPath(caminho, QColor(fundo))
        if self._barra:
            p.save()
            p.setClipPath(caminho)
            p.fillRect(QRectF(r.x(), r.y(), self._lb, r.height()), QColor(self._barra))
            p.restore()
        p.setPen(QPen(QColor(borda), 1.5 if self.hasFocus() else 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(caminho)
        if self.hasFocus():  # foco do teclado visível
            p.setPen(QPen(QColor(P["acao"]), 2))
            p.drawRoundedRect(r.adjusted(1.5, 1.5, -1.5, -1.5), self._raio - 1, self._raio - 1)


class CabecalhoTela(QWidget):
    """Cabeçalho padrão de tela: ícone no quadrado | título + subtítulo | (ações à direita, via `acoes`)."""

    def __init__(self, icone, titulo, subtitulo="", parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(ESPACO["m"])
        self.icone = QuadroIcone(icone, P["acao"], 46, raio=RAIO["l"])
        h.addWidget(self.icone, 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.titulo = texto(titulo, "titulo")
        self.titulo.setAccessibleName(titulo)
        self.sub = texto(subtitulo, "apoio", "mut", elidir=True)
        self.sub.setVisible(bool(subtitulo))
        col.addWidget(self.titulo)
        col.addWidget(self.sub)
        h.addLayout(col, 1)
        self.acoes = QHBoxLayout()
        self.acoes.setSpacing(ESPACO["s"])
        h.addLayout(self.acoes)

    def adicionar(self, *widgets):
        for w in widgets:
            self.acoes.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)
        return self
rotulo = texto  # nome alternativo, para módulos onde "texto" já é nome de variável
