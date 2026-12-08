"""Peças visuais da tela (cadastros): funções auxiliares e cartões. Separado de cadastros.py para que a página fique só com dados e ações."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout)
from organizador.ui.componentes.base import CartaoCor, Pilula, rotulo, tom_de
from organizador.ui.componentes.icones import RotuloIcone, com_icone, quadro
from organizador.ui.tema import disciplinas_visual as V
from organizador.ui.tema.paleta import P
from organizador.ui.tema.semana_visual import S
from organizador.ui.tema.tema import mix


def _quadro(icone, cor, lado=38):
    """Ícone Phosphor (chave de tema/icones.py) num quadrado com fundo na cor."""
    return quadro(icone, cor, lado)


def _pilula(texto, cor, altura=24):
    p = Pilula(texto, cor, altura=altura, papel="apoio", forte=True, alfa_fundo=36, alfa_borda=100)
    p.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return p


# tamanho antigo (px) -> papel da escala tipográfica
_PAPEL = {28: "titulo", 24: "indicador", 18: "destaque", 17: "secao", 16: "secao", 15: "corpo", 14: "corpo", 13: "compacto",
          12: "apoio", 11: "legenda"}


def _texto(txt, tam=13, cor=None, negrito=False, quebra=True):
    """Rótulo com papel da escala (pelo tamanho) e tom da paleta (pela cor); a aparência vem da folha de estilo."""
    return rotulo(txt, _PAPEL.get(tam, "corpo"), tom_de(cor) if cor else None, "forte" if negrito else None, quebra=quebra)


def _alfa(cor, a):
    c = QColor(cor)
    c.setAlpha(a)
    return c


def _soltar(layout):
    """Remove os itens do layout SEM destruir os widgets (serão reposicionados)."""
    while layout.count():
        layout.takeAt(0)


def _limpar(layout):
    while layout.count():
        w = layout.takeAt(0).widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()


def _botao(txt, primario=False, altura=36, icone=None):
    b = QPushButton(txt)
    if icone:  # ícone Phosphor na cor do texto do botão
        com_icone(b, icone, P["sobre_acao"] if primario else S["tx"])
    b.setMinimumHeight(altura)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setProperty("variante", "principal" if primario else "secundario")
    return b


class CartaoDisciplina(CartaoCor):
    """Cartão horizontal de uma disciplina: barra na cor dela, ícone, nome, 'semestre · código' e a pílula de tarefas."""
    clicado = Signal(int)

    def __init__(self, d):
        super().__init__(fundo=S["cartao"], borda=S["borda"], barra=d["cor"], larg_barra=5, raio=12, realce=_alfa(S["hoje"], 110), focavel=True)
        self.estilo_selecao(mix(S["painel"], S["hoje"], 0.10), S["hoje"])
        self.did, self.cor, self.sel = d["id"], d["cor"], False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 10, 12, 10)
        h.setSpacing(10)
        h.addWidget(_quadro(V.icone(d.get("icone")), d["cor"], 36), 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.nome = _texto(d["nome"], 15, S["tx3"] if d["arquivada"] else S["tx"], True)
        col.addWidget(self.nome)
        self.sec = V.rotulo_secundario(d)
        if self.sec:
            col.addWidget(_texto(self.sec, 12, S["tx2"]))
        h.addLayout(col, 1)
        self.n_tarefas = V.texto_tarefas(d["n_tarefas"])
        self.arquivada = bool(d["arquivada"])
        lado = QVBoxLayout()
        lado.setSpacing(4)
        lado.addWidget(_pilula(self.n_tarefas, S["acao"], 22), 0, Qt.AlignmentFlag.AlignRight)
        if self.arquivada:
            lado.addWidget(_pilula("Arquivada", S["anterior"], 20), 0, Qt.AlignmentFlag.AlignRight)
        h.addLayout(lado)

    def definir_sel(self, v):
        self.sel = v
        self.definir_selecionado(v)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit(self.did)


class CartaoCategoria(CartaoCor):
    clicado = Signal(int)

    def __init__(self, c):
        super().__init__(fundo=_alfa(c["cor"], 24), borda=_alfa(c["cor"], 130), raio=12, realce=c["cor"], focavel=True)
        self.cid, self.cor = c["id"], c["cor"]
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(c.get("descricao") or f"Ver as tarefas de “{c['nome']}” nesta disciplina")
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 10, 12, 10)
        h.setSpacing(10)
        h.addWidget(_quadro(V.icone(c.get("icone"), V.ICONE_PADRAO_CATEGORIA), c["cor"], 34), 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(_texto(c["nome"], 14, S["tx"], True))
        col.addWidget(_texto(V.texto_tarefas(c["n_tarefas"]), 12, S["tx2"]))
        h.addLayout(col, 1)
        h.addWidget(RotuloIcone("avancar", c["cor"], 16))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit(self.cid)

