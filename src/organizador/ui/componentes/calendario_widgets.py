"""Componentes visuais do Calendário. Tudo que depende só de números/cores está em ui/tema/calendario_visual.py."""
from datetime import date

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractButton, QDialog, QFrame, QLabel, QPushButton, QSizePolicy, QToolTip, QVBoxLayout, QWidget, QGridLayout

from organizador.ui.componentes.fluxo import FlowLayout  # noqa: F401  (reexportado para o Calendário)
from organizador.ui.componentes.icones import com_icone, pixmap
from organizador.ui.tema import calendario_visual as V
from organizador.ui.tema.tema import C

CAL = V.CAL


class FiltroCat(QAbstractButton):
    """Filtro de categoria: indicador colorido + ícone de "marcado" quando ativo + nome. Ativo = cor da categoria; inativo = neutro e opaco.
    Pode alternar entre nome completo e abreviado (o completo fica no tooltip)."""

    def __init__(self, chave, nome, nome_curto, cor_banco=None):
        super().__init__()
        self.cor, self.fundo, _ = V.estilo(chave, cor_banco)
        self.nome, self.curto, self.usar_curto = nome, nome_curto, False
        self.setCheckable(True)
        self.setChecked(True)
        self.setToolTip(nome)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._hover = False

    def _texto(self):
        return self.curto if self.usar_curto else self.nome

    def _fonte(self):
        f = QFont(self.font())
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.DemiBold if self.isChecked() else QFont.Weight.Normal)
        return f

    def sizeHint(self):
        fm = QFontMetrics(self._fonte())
        return QSize(14 + 8 + 6 + 12 + 6 + fm.horizontalAdvance(self._texto()) + 12, 30)

    def minimumSizeHint(self):
        return self.sizeHint()

    def definir_curto(self, curto):
        if curto != self.usar_curto:
            self.usar_curto = curto
            self.updateGeometry()
            self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ativo = self.isChecked()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        fundo = self.fundo if ativo else (CAL["hover"] if self._hover else CAL["celula"])
        borda = self.cor if ativo else (CAL["borda"] if self._hover else CAL["borda_suave"])
        p.setPen(QPen(QColor(borda), 1))
        p.setBrush(QColor(fundo))
        p.drawRoundedRect(r, 8, 8)
        cor_pt = QColor(self.cor)
        if not ativo:
            cor_pt.setAlphaF(0.4)  # cor "apagada" quando desligado
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(cor_pt)
        cy = self.height() / 2
        p.drawEllipse(QPoint(14, int(cy)), 4, 4)
        x = 14 + 4 + 6
        f = self._fonte()
        p.setFont(f)
        if ativo:
            p.drawPixmap(int(x), int(cy - 6), pixmap("concluir", self.cor, 12))
        x += 12 + 6
        p.setPen(QColor(CAL["texto"] if ativo else CAL["desab"]))
        p.drawText(QRectF(x, 0, self.width() - x - 6, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._texto())


class ItemLegenda(QWidget):
    def __init__(self, chave, nome, cor_banco=None):
        super().__init__()
        self.cor, _, _ = V.estilo(chave, cor_banco)
        self.nome = nome
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def _f(self):
        f = QFont(self.font())
        f.setPixelSize(12)
        return f

    def sizeHint(self):
        return QSize(14 + QFontMetrics(self._f()).horizontalAdvance(self.nome) + 6, 20)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.cor))
        p.drawRoundedRect(QRectF(0, self.height() / 2 - 4, 8, 8), 2.5, 2.5)
        p.setFont(self._f())
        p.setPen(QColor(CAL["texto2"]))
        p.drawText(QRectF(14, 0, self.width() - 14, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.nome)


class CelulaDia(QFrame):
    """Um dia da grade, desenhado por inteiro (número + etiquetas). A altura da célula nunca depende do conteúdo:
    a quantidade de etiquetas visíveis é calculada pelo espaço real e o excedente vira '+N outros itens'."""
    clicado = Signal(object)
    menu = Signal(object, object)  # (item sob o cursor, posição global) — botão direito numa etiqueta

    def __init__(self, d, estilos, selecionado):
        super().__init__()
        self.d, self.estilos, self.sel = d, estilos, selecionado
        self._hover, self._zonas = False, []
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setMinimumSize(0, 60)  # largura mínima ZERO: as sete colunas sempre cabem
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

    def sizeHint(self):
        return QSize(60, 80)

    def minimumSizeHint(self):
        return QSize(0, 60)

    # ----- geometria compartilhada entre pintura e tooltip -----
    def _calcula(self):
        """[(retângulo, tipo, item/None)] para 'etiqueta', 'mais' e 'badge'."""
        itens = self.d["itens"]
        cap = V.capacidade(self.height())
        vis, resto = V.distribuir(len(itens), cap)
        zonas, x, w, y = [], 6, self.width() - 12, V.TOPO_CELULA
        for it in itens[:vis]:
            zonas.append((QRectF(x, y, w, V.ALTURA_ETIQUETA), "etiqueta", it))
            y += V.ALTURA_ETIQUETA + V.ESPACO_ETIQUETA
        if resto:
            if cap > 0:
                zonas.append((QRectF(x, y, w, V.ALTURA_ETIQUETA), "mais", resto))
            else:
                zonas.append((QRectF(self.width() - 34, 6, 28, 18), "badge", len(itens)))
        return zonas

    def _estilo_item(self, it):
        return self.estilos.get(it["tipo"]) or V.estilo(it["tipo"], it.get("cor"))

    def paintEvent(self, _):
        d = self.d
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        no_mes, hoje = d["no_mes"], d["hoje"]
        if hoje:
            fundo, borda, esp = CAL["hoje_fundo"], CAL["ciano"], 2.0
        elif self.sel:
            fundo, borda, esp = CAL["hover"], CAL["destaque"], 1.5
        else:
            fundo = CAL["celula"] if no_mes else CAL["fora_fundo"]
            borda, esp = (CAL["borda"] if no_mes else CAL["borda_suave"]), 1.0
        if self._hover and not hoje:
            fundo, borda = CAL["hover"], (CAL["destaque"] if self.sel else "#35506B")
        elif self._hover:
            fundo = "#17334A"
        m = esp / 2
        p.setPen(QPen(QColor(borda), esp))
        p.setBrush(QColor(fundo))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(m, m, -m, -m), 10, 10)
        f = QFont(self.font())
        f.setPixelSize(13 if no_mes else 12)
        f.setWeight(QFont.Weight.DemiBold if no_mes else QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor(CAL["ciano"] if hoje else CAL["texto"] if no_mes else CAL["desab"]))
        p.drawText(QRectF(10, 6, self.width() - 40, 20), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, V.rotulo_dia(d))
        if d["carga"] == "alta":  # carga alta do dia (mantido da versão anterior), discreto
            p.drawPixmap(self.width() - 24, 9, pixmap("atencao", C["alerta"], 14))
        self._zonas = self._calcula()
        fp = QFont(self.font())
        fp.setPixelSize(11)
        for r, tipo, dado in self._zonas:
            if tipo == "etiqueta":
                self._etiqueta(p, r, dado, fp)
            elif tipo == "mais":
                p.setFont(fp)
                p.setPen(QColor(CAL["texto2"]))
                p.drawText(r.adjusted(4, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, V.texto_mais(dado))
            else:  # sem espaço nem para uma etiqueta: só a quantidade
                p.setPen(QPen(QColor(CAL["borda"]), 1))
                p.setBrush(QColor(CAL["controle"]))
                p.drawRoundedRect(r, 6, 6)
                p.setFont(fp)
                p.setPen(QColor(CAL["texto"]))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(dado))

    def _etiqueta(self, p, r, it, fonte):
        cor, fundo, icone = self._estilo_item(it)
        feita = it["concluido"]
        p.save()
        if feita:
            p.setOpacity(0.55)
        cam = QPainterPath()
        cam.addRoundedRect(r, 6, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(fundo))
        p.drawPath(cam)
        p.setClipPath(cam)
        p.fillRect(QRectF(r.x(), r.y(), 3, r.height()), QColor(cor))  # faixa lateral na cor da categoria
        p.setClipping(False)
        f = QFont(fonte)
        f.setStrikeOut(feita)
        p.setFont(f)
        x = r.x() + 8
        if r.width() >= 120:  # ícone só quando há espaço
            p.drawPixmap(int(x), int(r.y() + (r.height() - 12) / 2), pixmap(icone, cor, 12))
            x += 16
        texto = QFontMetrics(f).elidedText(it["titulo"], Qt.TextElideMode.ElideRight, max(0, int(r.right() - x - 4)))
        p.setPen(QColor(CAL["texto"]))
        p.drawText(QRectF(x, r.y(), r.right() - x - 2, r.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, texto)
        p.restore()

    # ----- interação -----
    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit(self)

    def contextMenuEvent(self, e):
        for r, tipo, dado in self._zonas:
            if tipo == "etiqueta" and r.contains(e.pos().x(), e.pos().y()):
                self.menu.emit(dado, e.globalPos())
                return

    def event(self, e):
        if e.type() == QEvent.Type.ToolTip:
            QToolTip.showText(e.globalPos(), self._dica(e.pos()), self)
            return True
        return super().event(e)

    def _dica(self, pos):
        for r, tipo, dado in self._zonas:
            if r.contains(pos.x(), pos.y()):
                if tipo == "etiqueta":
                    hora = f"{dado['hora']} · " if dado["hora"] else ""
                    return f"{hora}{dado['titulo']}\n{dado['tipo_nome']}" + (f" · {dado['disciplina_nome']}" if dado["disciplina_nome"] else "")
                break
        d = self.d
        dt = date.fromisoformat(d["data"])
        base = f"{dt.day:02d}/{dt.month:02d}/{dt.year}"
        if not d["total"]:
            return f"{base}: nada cadastrado. Clique para ver o dia."
        return f"{base}: {d['pendentes']} pendente(s) de {d['total']} · carga {d['carga']}" + \
            (f"\nImportante: {', '.join(d['importantes'])}" if d["importantes"] else "")


class SeletorMes(QDialog):
    """Popover para ir direto a outro mês/ano (fecha ao clicar fora ou ao escolher)."""
    escolhido = Signal(int, int)

    def __init__(self, ano, mes, meses, parent=None):
        super().__init__(parent)
        self.setObjectName("popover_cal")
        self.setWindowFlags(Qt.WindowType.Popup)
        self.ano = ano
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(8)
        topo = QGridLayout()
        ant, prox = com_icone(QPushButton(), "voltar", CAL["texto"]), com_icone(QPushButton(), "avancar", CAL["texto"])
        for b in (ant, prox):
            b.setObjectName("cal_btn")
            b.setFixedSize(32, 32)
        self.rot_ano = QLabel(str(ano))
        self.rot_ano.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rot_ano.setProperty("papel", "secao")
        ant.clicked.connect(lambda _=False: self._ano(-1))
        prox.clicked.connect(lambda _=False: self._ano(1))
        topo.addWidget(ant, 0, 0)
        topo.addWidget(self.rot_ano, 0, 1)
        topo.addWidget(prox, 0, 2)
        topo.setColumnStretch(1, 1)
        v.addLayout(topo)
        g = QGridLayout()
        g.setSpacing(6)
        self.botoes = []
        for i, nome in enumerate(meses):
            b = QPushButton(nome[:3].capitalize())
            b.setObjectName("cal_btn")
            b.setToolTip(nome.capitalize())
            b.setMinimumWidth(56)
            b.clicked.connect(lambda _=False, m=i + 1: self._escolhe(m))
            g.addWidget(b, i // 3, i % 3)
            self.botoes.append(b)
        v.addLayout(g)
        self.mes_atual = mes
        self._marca()

    def _ano(self, d):
        self.ano += d
        self.rot_ano.setText(str(self.ano))

    def _marca(self):
        for i, b in enumerate(self.botoes):
            if i + 1 == self.mes_atual:  # mês exibido no calendário
                b.setProperty("atual", True)  # mês exibido: estilo na folha única (QPushButton#cal_btn[atual="true"])

    def _escolhe(self, mes):
        self.escolhido.emit(self.ano, mes)
        self.accept()
