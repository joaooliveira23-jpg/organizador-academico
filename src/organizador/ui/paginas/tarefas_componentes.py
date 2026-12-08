"""Peças visuais da tela (tarefas): funções auxiliares e cartões. Separado de tarefas.py para que a página fique só com dados e ações."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHBoxLayout, QSizePolicy, QWidget)
from organizador.ui.componentes.base import CartaoCor, Pilula
from organizador.ui.componentes.icones import quadro
from organizador.ui.tema import tarefas_visual as T
from organizador.ui.tema.paleta import P
from organizador.ui.tema.semana_visual import S
from organizador.ui.tema.tema import mix


NOME_STATUS = T.NOME_STATUS


NOME_PRIO = T.NOME_PRIO


COR_ESTADO_PRAZO = {"sem": S["tx3"], "normal": S["tx"], "hoje": P["alerta"], "atrasado": P["perigo"], "concluida": S["tx3"]}


def _pilula(texto, cor, altura=26, icone=None):
    """Etiqueta totalmente arredondada (prioridade/status): desenhada na cor, com ícone opcional."""
    p = Pilula(texto, cor, altura=altura, icone=icone, papel="apoio", forte=True, alfa_fundo=36, alfa_borda=100)
    p.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return p


def rgba_q(cor, alfa):
    c = QColor(cor)
    c.setAlpha(alfa)
    return c


def _quadro(icone, cor, lado=38, redondo=False):
    """Ícone Phosphor (chave de tema/icones.py) num quadrado (ou círculo) com fundo na cor."""
    return quadro(icone, cor, lado, raio=lado // 2 if redondo else 10)


class CartaoLinha(CartaoCor):
    """Cartão horizontal de UMA tarefa (registro original). Só emite eventos; quem decide é a página.
    Superfície desenhada: barra na cor da disciplina; selecionado = fundo/borda ciano; realce ao passar o mouse."""
    clicado = Signal(int, object)
    duplo = Signal(int)

    def __init__(self, tid, cor_barra):
        super().__init__(fundo=S["painel"], borda=S["borda"], barra=cor_barra, larg_barra=5, raio=12, realce=rgba_q(S["hoje"], 110),
                         focavel=True)
        self.estilo_selecao(mix(S["painel"], S["hoje"], 0.10), S["hoje"])
        self.tid, self.cor_barra, self.sel = tid, cor_barra, False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def definir_sel(self, v):
        self.sel = v
        self.definir_selecionado(v)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit(self.tid, e.modifiers())

    def keyPressEvent(self, e):  # Espaço seleciona (como clique); Enter abre para editar (como duplo clique)
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.duplo.emit(self.tid)
        else:
            super().keyPressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.duplo.emit(self.tid)


def _envolver(pilula):
    """Coluna de largura proporcional com a etiqueta alinhada à esquerda (não estica a pílula)."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(pilula)
    h.addStretch()
    return w


def _tem(mods, nome):
    return bool(mods & getattr(Qt.KeyboardModifier, nome))


def _esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

