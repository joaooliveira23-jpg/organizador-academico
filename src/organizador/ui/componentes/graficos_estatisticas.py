"""Gráficos da aba Estatísticas, desenhados com QPainter no padrão das ilustrações aprovadas.

Recebem os dados PRONTOS do EstatisticasServico (nenhuma consulta aqui) e só desenham. Todos aceitam teclado:
setas movem o ponto em foco, Enter/Espaço abre o item (quando há ação) e o texto do ponto aparece como dica.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from organizador.servicos.estatisticas_servico import DIAS_ABREV, MESES_ABREV, fmt_duracao
from organizador.ui.tema.paleta import P

COR_ATUAL = P["acao"]
COR_REF = P["referencia"]
COR_NEUTRA = P["tx3"]  # registros sem disciplina ou disciplina sem cor


def cor_disciplina(cor):
    return QColor(cor) if cor and QColor(cor).isValid() else QColor(COR_NEUTRA)
PASSOS_MIN = (5, 10, 15, 30, 60, 120, 180, 240, 300, 360, 480, 600, 720, 960, 1200, 1440, 2400, 3600, 6000)


def escala(maximo_s, divisoes=4):
    """(topo_s, passo_s) "redondos" para o eixo de tempo: 15min, 30min, 1h, 2h..."""
    m = max(maximo_s, 1) / 60
    for p in PASSOS_MIN:
        if m <= p * divisoes:
            return p * 60 * max(1, math.ceil(m / p)), p * 60
    p = math.ceil(m / divisoes / 60) * 60
    return p * 60 * divisoes, p * 60


def rotulo_eixo(s):
    return "0" if s == 0 else fmt_duracao(s)


def dia_curto(d):
    return DIAS_ABREV[d.weekday()].capitalize()


def _fonte(w, px, peso=QFont.Weight.Normal):
    f = QFont(w.font())
    f.setPixelSize(px)
    f.setWeight(peso)
    return f


def _cor(c, alfa=255):
    q = QColor(c)
    q.setAlpha(alfa)
    return q


class _Base(QWidget):
    """Foco por Tab, anel de foco, índice "em foco" controlado pelas setas e dica com o texto do ponto."""
    ativado = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        # TabFocus, como os cartões das outras abas: o Tab chega aqui; o clique do mouse não deixa o anel de foco
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setMouseTracking(True)
        self._i = -1

    def _n(self):
        return 0

    def _texto(self, i):
        return ""

    def _centro(self, i):
        return QPointF(self.width() / 2, self.height() / 2)

    def _ativavel(self, i):
        return False

    def _mostrar(self, i, pos=None):
        self._i = i
        self.update()
        if 0 <= i < self._n():
            QToolTip.showText(self.mapToGlobal((pos or self._centro(i)).toPoint()), self._texto(i), self)
            self.setAccessibleDescription(self._texto(i))

    def keyPressEvent(self, e):
        n = self._n()
        if n and e.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Home, Qt.Key.Key_End):
            i = self._i if self._i >= 0 else -1
            i = {Qt.Key.Key_Left: max(0, i - 1), Qt.Key.Key_Right: min(n - 1, i + 1),
                 Qt.Key.Key_Home: 0, Qt.Key.Key_End: n - 1}[e.key()]
            self._mostrar(i)
            return
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self._ativavel(self._i):
            self.ativado.emit(self._i)
            return
        super().keyPressEvent(e)

    def leaveEvent(self, e):
        if not self.hasFocus():
            self._i = -1
        self.update()
        super().leaveEvent(e)

    def focusInEvent(self, e):
        self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self.update()
        super().focusOutEvent(e)

    def _anel(self, p):
        if self.hasFocus():
            p.setPen(QPen(QColor(P["acao"]), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)

    def _grade_y(self, p, a, topo, passo, y_de):
        p.setFont(_fonte(self, 12))
        v = 0
        while v <= topo + 1:
            y = y_de(v)
            p.setPen(QPen(_cor(P["borda"], 200), 1))
            p.drawLine(QPointF(a.left(), y), QPointF(a.right(), y))
            p.setPen(QColor(P["tx2"]))
            p.drawText(QRectF(0, y - 9, a.left() - 10, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       rotulo_eixo(v))
            v += passo
        p.setPen(QPen(QColor(P["tx3"]), 1))
        p.drawLine(QPointF(a.left(), a.top() - 4), QPointF(a.left(), a.bottom()))


class GraficoDias(_Base):
    """Tempo por dia (ou por semana, em intervalos longos), com o valor escrito sobre cada barra.

    Normal: todas as colunas em ciano. Mouse (ou foco do teclado) sobre uma coluna: SÓ ela vira segmentos empilhados
    na cor cadastrada de cada disciplina, com altura proporcional ao tempo dela no dia (em segundos), mantendo a altura
    total, a escala e o rótulo; ao lado aparece uma caixa com a data, o total e, por disciplina, cor, nome, duração e
    porcentagem (em texto, para não depender só da cor). A composição já vem pronta do serviço: o mouse só redesenha.
    Dia futuro: sem barra, rótulo apagado e traço tracejado na base. Clique ou Enter num dia passado emite
    `ativado(índice)` (a página abre os registros daquele dia)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pontos, self.hoje = [], None
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAccessibleName("Gráfico de tempo por dia")

    def definir(self, pontos, hoje):
        self.pontos, self.hoje = pontos, hoje
        self._i = min(self._i, len(pontos) - 1)
        total = sum(p["tempo_s"] for p in pontos)
        self.setAccessibleDescription(f"{len(pontos)} barras; total {fmt_duracao(total)}. Use as setas para percorrer.")
        self.update()

    def _n(self):
        return len(self.pontos)

    def _area(self):
        return QRectF(70, 26, self.width() - 82, self.height() - 56)

    def _barra(self, i):
        a = self._area()
        larg = a.width() / max(1, len(self.pontos))
        return QRectF(a.left() + i * larg, a.top(), larg, a.height())

    def _centro(self, i):
        return self._barra(i).center()

    def _ativavel(self, i):
        return 0 <= i < len(self.pontos) and not self.pontos[i]["futuro"]

    def _quando(self, p):
        if p["ini"] == p["fim"]:
            d = p["ini"]
            return f"{dia_curto(d)}, {d.day} {MESES_ABREV[d.month - 1]}"
        return f"{p['ini'].strftime('%d/%m')} a {p['fim'].strftime('%d/%m')}"

    def _texto(self, i):
        p = self.pontos[i]
        if p["futuro"]:
            return f"{self._quando(p)}: ainda não chegou"
        if not p["tempo_s"]:
            return f"{self._quando(p)}: sem estudo registrado"
        partes = [f"{c['nome']} {fmt_duracao(c['tempo_s'])} ({c['pct']:.0f}%)" for c in p["composicao"]]
        return f"{self._quando(p)}: {fmt_duracao(p['tempo_s'])}. " + "; ".join(partes) + ". Enter abre os registros"

    def _mostrar(self, i, pos=None):
        """Sem dica do sistema: a caixa é desenhada no próprio gráfico; o texto vai para o leitor de tela."""
        self._i = i
        if 0 <= i < self._n():
            self.setAccessibleDescription(self._texto(i))
        self.update()

    def _indice(self, pos):
        for i in range(len(self.pontos)):
            if self._barra(i).contains(pos):
                return i
        return -1

    def mouseMoveEvent(self, e):
        i = self._indice(e.position())
        if i != self._i:
            self._mostrar(i)
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._ativavel(i) else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, e):  # ao sair com o mouse, volta ao ciano (o foco do teclado continua mostrando)
        if not self.hasFocus():
            self._i = -1
        self.update()
        QWidget.leaveEvent(self, e)

    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(e)
        i = self._indice(e.position())
        if self._ativavel(i):
            self.ativado.emit(i)

    def _altura(self, x, topo):
        return max(3, self._area().height() * x["tempo_s"] / topo)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a = self._area()
        topo, passo = escala(max([x["tempo_s"] for x in self.pontos] + [0]))
        self._grade_y(p, a, topo, passo, lambda v: a.bottom() - a.height() * v / topo)
        n = len(self.pontos)
        passo_rot = 1 if n <= 16 else max(1, round(n / 10))
        for i, x in enumerate(self.pontos):
            r = self._barra(i)
            lb = min(r.width() * 0.68, 46)
            cx = r.center().x()
            eh_hoje = self.hoje is not None and x["ini"] <= self.hoje <= x["fim"]
            if x["futuro"]:
                p.setPen(QPen(QColor(P["tx3"]), 1.2, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(cx - lb / 3, a.bottom() - 2), QPointF(cx + lb / 3, a.bottom() - 2))
            elif x["tempo_s"] > 0:
                h = self._altura(x, topo)
                coluna = QRectF(cx - lb / 2, a.bottom() - h, lb, h)
                path = QPainterPath()
                path.addRoundedRect(coluna, 3, 3)
                if i == self._i and x["composicao"]:
                    self._segmentos(p, path, coluna, x)
                else:
                    p.fillPath(path, QColor(COR_ATUAL))
                if r.width() >= 44:  # total sobre a coluna (o mesmo antes, durante e depois do hover)
                    p.setFont(_fonte(self, 12, QFont.Weight.DemiBold))
                    p.setPen(QColor(P["tx"]))
                    p.drawText(QRectF(r.left() - 8, a.bottom() - h - 20, r.width() + 16, 18), Qt.AlignmentFlag.AlignHCenter,
                               fmt_duracao(x["tempo_s"]))
            if i % passo_rot == 0 or eh_hoje or i == self._i:
                p.setFont(_fonte(self, 13, QFont.Weight.Bold if (eh_hoje or i == self._i) else QFont.Weight.Normal))
                p.setPen(QColor(P["hoje"] if eh_hoje else (P["tx3"] if x["futuro"] else P["tx"])))
                rot = x["rotulo"].capitalize() if x["ini"] == x["fim"] and not x["rotulo"].isdigit() else x["rotulo"]
                p.drawText(QRectF(r.left() - 8, a.bottom() + 6, r.width() + 16, 20), Qt.AlignmentFlag.AlignHCenter, rot)
        if 0 <= self._i < n:
            self._caixa(p, self._i, topo)
        self._anel(p)

    @staticmethod
    def _segmentos(p, path, coluna, x):
        """Empilha as disciplinas de baixo para cima (a maior embaixo). Cada fronteira sai da soma ACUMULADA em segundos
        sobre o total, então os segmentos fecham exatamente a altura da coluna, sem sobra de arredondamento."""
        p.save()
        p.setClipPath(path)
        total = x["tempo_s"]
        acum = 0
        for c in x["composicao"]:
            y0 = coluna.bottom() - coluna.height() * acum / total
            acum += c["tempo_s"]
            y1 = coluna.bottom() - coluna.height() * acum / total
            p.fillRect(QRectF(coluna.left(), y1, coluna.width(), y0 - y1), cor_disciplina(c["cor"]))
        p.restore()

    def _caixa(self, p, i, topo):
        """Caixa de informação ao lado da coluna: data · total e, por disciplina, cor, nome, duração e porcentagem."""
        x = self.pontos[i]
        r = self._barra(i)
        titulo = f"{self._quando(x)} · {fmt_duracao(x['tempo_s'])}" if x["tempo_s"] else self._quando(x)
        linhas = [(c["cor"], c["nome"], f"{fmt_duracao(c['tempo_s'])} · {c['pct']:.0f}%") for c in x["composicao"]]
        if not linhas:
            linhas = [(None, "Ainda não chegou" if x["futuro"] else "Sem estudo registrado", "")]
        f_tit, f_txt, f_val = _fonte(self, 13, QFont.Weight.Bold), _fonte(self, 12), _fonte(self, 12)
        p.setFont(f_tit)
        larg_tit = p.fontMetrics().horizontalAdvance(titulo)
        p.setFont(f_txt)
        fm = p.fontMetrics()
        larg_nome = min(170, max([fm.horizontalAdvance(n) for _, n, _ in linhas] + [0]))
        larg_val = max([fm.horizontalAdvance(v) for _, _, v in linhas] + [0])
        larg = max(larg_tit, 18 + larg_nome + 14 + larg_val) + 24
        alt = 34 + 22 * len(linhas) + 8
        bx = r.center().x() + min(r.width() * 0.34, 23) + 10
        if bx + larg > self.width() - 4:  # sem espaço à direita: abre à esquerda da coluna
            bx = r.center().x() - min(r.width() * 0.34, 23) - 10 - larg
        bx = max(4, bx)
        topo_col = self._area().bottom() - (self._altura(x, topo) if x["tempo_s"] else 0)
        by = min(max(4, topo_col - 10), self.height() - alt - 4)
        caixa = QRectF(bx, by, larg, alt)
        p.setPen(QPen(QColor(P["borda"]), 1))
        p.setBrush(_cor(P["cartao"], 245))
        p.drawRoundedRect(caixa, 8, 8)
        p.setFont(f_tit)
        p.setPen(QColor(P["tx"]))
        p.drawText(QRectF(bx + 12, by + 8, larg - 24, 20), Qt.AlignmentFlag.AlignVCenter, titulo)
        y = by + 34
        for cor, nome, val in linhas:
            if cor is not None or x["composicao"]:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(cor_disciplina(cor))
                p.drawEllipse(QPointF(bx + 18, y + 10), 5, 5)
                xn = bx + 30
            else:
                xn = bx + 12
            p.setFont(f_txt)
            p.setPen(QColor(P["tx"] if x["composicao"] else P["tx2"]))
            p.drawText(QRectF(xn, y, larg_nome + 4, 20), Qt.AlignmentFlag.AlignVCenter,
                       fm.elidedText(nome, Qt.TextElideMode.ElideRight, int(larg_nome)))
            if val:
                p.setFont(f_val)
                p.setPen(QColor(P["tx2"]))
                p.drawText(QRectF(bx + 12, y, larg - 24, 20), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, val)
            y += 22


class LinhaBarra(QWidget):
    """Uma disciplina em "Por disciplina": nome à esquerda, tempo à direita e a barra (na mesma escala para todas, na
    cor cadastrada da disciplina) logo abaixo. Clique/Enter abre o detalhe."""
    clicado = Signal()

    def __init__(self, nome, tempo_s, pct, maximo_s, extra="", clicavel=True, destacado=False, cor=None, parent=None):
        super().__init__(parent)
        self.nome, self.tempo_s, self.pct, self.maximo_s, self.extra = nome, tempo_s, pct, maximo_s, extra
        self.cor = cor_disciplina(cor)  # cor cadastrada da disciplina (neutra se não houver); textos ficam nas cores do tema
        self.clicavel, self.destacado, self._sob = clicavel, destacado, False
        self.setFixedHeight(48)
        self.setMinimumWidth(220)
        if clicavel:
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        txt = f"{nome}{extra}: {fmt_duracao(tempo_s)} ({pct:.0f}% do total)"
        self.setAccessibleName(txt + (". Enter abre o detalhe" if clicavel else ""))
        self.setToolTip(txt + ("\nClique para ver o detalhe e comparar períodos" if clicavel else ""))

    def enterEvent(self, e):
        self._sob = True
        self.update()

    def leaveEvent(self, e):
        self._sob = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.clicavel:
            self.clicado.emit()

    def keyPressEvent(self, e):
        if self.clicavel and e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicado.emit()
            return
        super().keyPressEvent(e)

    def focusInEvent(self, e):
        self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self.update()
        super().focusOutEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._sob or self.hasFocus() or self.destacado:
            p.setPen(QPen(QColor(P["acao"]) if (self.hasFocus() or self.destacado) else _cor(P["acao"], 120), 1.2))
            p.setBrush(_cor(P["acao"], 26))
            p.drawRoundedRect(r, 8, 8)
        larg_val = 96
        p.setFont(_fonte(self, 14, QFont.Weight.Medium))
        p.setPen(QColor(P["tx"]))
        fm = p.fontMetrics()
        w_nome = r.width() - 24 - larg_val
        larg_extra = fm.horizontalAdvance(self.extra) if self.extra else 0
        nome = fm.elidedText(self.nome, Qt.TextElideMode.ElideRight, int(w_nome - larg_extra))
        p.drawText(QRectF(12, 4, w_nome, 22), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, nome)
        if self.extra:
            p.setFont(_fonte(self, 12))
            p.setPen(QColor(P["tx3"]))
            p.drawText(QRectF(14 + fm.horizontalAdvance(nome), 4, w_nome, 22), Qt.AlignmentFlag.AlignVCenter, self.extra)
        p.setFont(_fonte(self, 14, QFont.Weight.Medium))
        p.setPen(QColor(P["tx"]))
        p.drawText(QRectF(r.right() - larg_val, 4, larg_val - 10, 22), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   fmt_duracao(self.tempo_s))
        trilho = QRectF(12, 31, r.width() - 24 - larg_val, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_cor(P["borda"], 190))
        p.drawRoundedRect(trilho, 4, 4)
        if self.tempo_s > 0 and self.maximo_s > 0:
            p.setBrush(self.cor)
            p.drawRoundedRect(QRectF(trilho.left(), trilho.top(), max(6, trilho.width() * self.tempo_s / self.maximo_s), 8), 4, 4)


def _pilula(p, w, x, y, texto, cor, cheia):
    """Rótulo em pílula junto à série: cheia (série atual) ou contornada (referência)."""
    p.setFont(_fonte(w, 13, QFont.Weight.Bold))
    fm = p.fontMetrics()
    larg = fm.horizontalAdvance(texto) + 22
    r = QRectF(x, y - 13, larg, 26)
    if cheia:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(cor))
    else:
        p.setPen(QPen(QColor(cor), 1.2))
        p.setBrush(QColor(P["cartao"]))
    p.drawRoundedRect(r, 5, 5)
    p.setPen(QColor(P["sobre_acao"] if cheia else P["tx"]))
    p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
    return r


class GraficoComparacao(_Base):
    """Detalhe da disciplina: 'total' (duas barras horizontais na mesma escala, a partir de zero, com os valores
    escritos) ou 'ritmo' (tempo acumulado por dia, alinhado pelo dia do período; dias sem estudo mantêm o nível,
    dias futuros ficam sem ponto, o corte da comparação é marcado; série atual cheia, referência tracejada e o nome de
    cada período numa pílula junto à linha, com o total)."""
    LARG_ROTULOS = 230

    def __init__(self, parent=None):
        super().__init__(parent)
        self.modo, self.d = "total", None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Gráfico de comparação entre períodos")

    def definir(self, detalhe, modo=None):
        self.d = detalhe
        if modo:
            self.modo = modo
        self._i = -1
        self.setFixedHeight(150 if self.modo == "total" else 250)
        a, r = detalhe["atual"], detalhe["ref"]
        self.setAccessibleDescription(f"{a['rotulo']}: {fmt_duracao(a['total_s'])}; {r['rotulo']}: {fmt_duracao(r['total_s'])}."
                                      + (" Use as setas para percorrer os dias." if self.modo == "ritmo" else ""))
        self.update()

    # ---------- ritmo: geometria ----------
    def _len(self):
        return max(len(self.d["atual"]["serie"]), len(self.d["ref"]["serie"])) if self.d else 0

    def _n(self):
        return self._len() if self.modo == "ritmo" else 0

    def _area(self):
        larg_rot = min(self.LARG_ROTULOS, self.width() * 0.32)
        return QRectF(76, 18, self.width() - 84 - larg_rot, self.height() - 50)

    def _x(self, i):
        a, n = self._area(), self._len()
        return a.left() + (a.width() * i / (n - 1) if n > 1 else a.width() / 2)

    def _topo(self):
        m = max([x["acumulado_s"] or 0 for s in ("atual", "ref") for x in self.d[s]["serie"]] + [0])
        return escala(m, 3)[0]

    def _y(self, v):
        a = self._area()
        return a.bottom() - a.height() * v / self._topo()

    def _centro(self, i):
        x = self.d["atual"]["serie"][i] if i < len(self.d["atual"]["serie"]) else None
        v = x["acumulado_s"] if x and x["acumulado_s"] is not None else 0
        return QPointF(self._x(i), self._y(v))

    def _texto(self, i):
        linhas = [f"Dia {i + 1} do período"]
        for k in ("atual", "ref"):
            lado = self.d[k]
            if i >= len(lado["serie"]):
                continue
            x = lado["serie"][i]
            dia = f"{dia_curto(x['data'])} {x['data'].strftime('%d/%m/%Y')}"
            if x["acumulado_s"] is None:
                linhas.append(f"{lado['rotulo']} — {dia}: " + ("ainda não chegou" if x["futuro"] else "fora da comparação"))
            else:
                linhas.append(f"{lado['rotulo']} — {dia}: {fmt_duracao(x['tempo_s'])} no dia · {fmt_duracao(x['acumulado_s'])} acumulado")
        return "\n".join(linhas)

    def mouseMoveEvent(self, e):
        if self.modo != "ritmo" or not self.d:
            return
        a, n = self._area(), self._len()
        if not (a.left() - 12 <= e.position().x() <= a.right() + 12) or n == 0:
            return
        i = round((e.position().x() - a.left()) / (a.width() / (n - 1))) if n > 1 else 0
        i = max(0, min(n - 1, i))
        if i != self._i:
            self._mostrar(i, e.position())

    # ---------- desenho ----------
    def paintEvent(self, _):
        if not self.d:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        (self._total if self.modo == "total" else self._ritmo)(p)
        self._anel(p)

    def _total(self, p):
        lados = [(self.d["atual"], COR_ATUAL), (self.d["ref"], COR_REF)]
        topo = max(1, max(l["total_s"] for l, _ in lados))
        larg_rot = min(200, self.width() * 0.3)
        x0, x1 = larg_rot + 18, self.width() - 110
        y = 20
        for lado, cor in lados:
            p.setFont(_fonte(self, 14, QFont.Weight.Bold))
            p.setPen(QColor(P["tx"]))
            fm = p.fontMetrics()
            p.drawText(QRectF(12, y - 4, larg_rot, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       fm.elidedText(lado["rotulo"], Qt.TextElideMode.ElideRight, int(larg_rot)))
            p.setFont(_fonte(self, 12))
            p.setPen(QColor(P["tx2"]))
            n = lado["analisado"][2]
            sub = f"{n} {'dia' if n == 1 else 'dias'}" + (f" · {fmt_duracao(lado['media_dia_s'])}/dia" if n else "")
            p.drawText(QRectF(12, y + 16, larg_rot, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, sub)
            trilho = QRectF(x0, y + 2, x1 - x0, 26)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_cor(P["borda"], 140))
            p.drawRoundedRect(trilho, 5, 5)
            if lado["total_s"] > 0:
                p.setBrush(QColor(cor))
                p.drawRoundedRect(QRectF(x0, y + 2, max(6, trilho.width() * lado["total_s"] / topo), 26), 5, 5)
            p.setFont(_fonte(self, 15, QFont.Weight.Bold))
            p.setPen(QColor(P["tx"]))
            p.drawText(QRectF(x1 + 10, y + 2, 100, 26), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       fmt_duracao(lado["total_s"]))
            y += 62
        p.setPen(QPen(QColor(P["tx3"]), 1))
        p.drawLine(QPointF(x0, 16), QPointF(x0, y - 22))
        p.setFont(_fonte(self, 11))
        p.drawText(QRectF(x0 - 20, y - 22, 40, 16), Qt.AlignmentFlag.AlignHCenter, "0")

    def _ritmo(self, p):
        a = self._area()
        n = self._len()
        topo = self._topo()
        self._grade_y(p, a, topo, escala(topo, 3)[1], self._y)
        semanal = self.d["atual"]["periodo"].tipo == "semana"
        passo_x = 1 if n <= 10 else max(1, round(n / 8))
        p.setFont(_fonte(self, 13))
        for i in range(n):
            if i % passo_x and i != n - 1:
                continue
            p.setPen(QPen(_cor(P["borda"], 150), 1))
            p.drawLine(QPointF(self._x(i), a.top()), QPointF(self._x(i), a.bottom()))
            p.setPen(QColor(P["tx"]))
            t = dia_curto(self.d["atual"]["serie"][i]["data"]) if semanal and i < len(self.d["atual"]["serie"]) else f"Dia {i + 1}"
            p.drawText(QRectF(self._x(i) - 34, a.bottom() + 8, 68, 18), Qt.AlignmentFlag.AlignHCenter, t)
        if self.d["corte"]:  # corte da comparação: linha discreta no último dia decorrido
            xc = self._x(self.d["corte"] - 1)
            p.setPen(QPen(_cor(P["hoje"], 120), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(xc, a.top()), QPointF(xc, a.bottom()))
        finais = {}
        for k, cor, estilo in (("ref", COR_REF, Qt.PenStyle.DashLine), ("atual", COR_ATUAL, Qt.PenStyle.SolidLine)):
            pts = [(i, x["acumulado_s"]) for i, x in enumerate(self.d[k]["serie"]) if x["acumulado_s"] is not None]
            if not pts:
                continue
            path = QPainterPath(QPointF(self._x(pts[0][0]), self._y(pts[0][1])))
            for i, v in pts[1:]:
                path.lineTo(QPointF(self._x(i), self._y(v)))
            p.setPen(QPen(QColor(cor), 2.6, estilo, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(cor))
            i, v = pts[-1]
            p.drawEllipse(QPointF(self._x(i), self._y(v)), 5, 5)
            if 0 <= self._i < len(pts):
                j, vj = pts[self._i]
                p.drawEllipse(QPointF(self._x(j), self._y(vj)), 4, 4)
            finais[k] = (cor, pts[-1])
        # pílulas à direita, cada uma ligada ao fim da sua linha (sem sobrepor)
        x_rot = a.right() + 14
        ys = {k: self._y(v) for k, (_, (_, v)) in finais.items()}
        if len(ys) == 2 and abs(ys["atual"] - ys["ref"]) < 32:
            meio = (ys["atual"] + ys["ref"]) / 2
            cima = "atual" if ys["atual"] <= ys["ref"] else "ref"
            ys[cima], ys["ref" if cima == "atual" else "atual"] = meio - 17, meio + 17
        for k in ("ref", "atual"):
            if k not in finais:
                continue
            cor, (i, v) = finais[k]
            p.setPen(QPen(QColor(cor), 1.6, Qt.PenStyle.SolidLine if k == "atual" else Qt.PenStyle.DashLine))
            p.drawLine(QPointF(self._x(i) + 6, self._y(v)), QPointF(x_rot, ys[k]))
            txt = f"{self.d[k]['rotulo']} · {fmt_duracao(v)}"
            fm_larg = self.width() - x_rot - 4
            p.setFont(_fonte(self, 13, QFont.Weight.Bold))
            txt = p.fontMetrics().elidedText(txt, Qt.TextElideMode.ElideMiddle, int(fm_larg - 22))
            _pilula(p, self, x_rot, ys[k], txt, cor, cheia=(k == "atual"))
        if 0 <= self._i < n:
            p.setPen(QPen(_cor(P["tx2"], 120), 1))
            p.drawLine(QPointF(self._x(self._i), a.top()), QPointF(self._x(self._i), a.bottom()))
