"""Peças visuais da tela (semana): funções auxiliares e cartões. Separado de semana.py para que a página fique só com dados e ações."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QSizePolicy, QVBoxLayout)
from organizador.ui.componentes.base import CartaoCor, Pilula, rotulo, tom_de
from organizador.ui.componentes.icones import RotuloIcone, quadro
from organizador.ui.componentes.texto import BotaoElidido
from organizador.ui.tema.paleta import P
from organizador.ui.tema.tema import C


DIAS = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"]


CURTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


NOME_PRIO = {"alta": "Alta", "media": "Média", "baixa": "Baixa"}


NOME_STATUS = {"a_fazer": "A fazer", "em_andamento": "Em andamento", "concluida": "Concluída", "cancelada": "Cancelada"}


NOME_CARGA = {"baixa": "Carga baixa", "media": "Carga média", "alta": "Carga alta"}


COR_CARGA = {"baixa": C["verde"], "media": C["azul"], "alta": C["amar"]}  # nunca só cor: sempre com a contagem


LIM_LISTA = 3  # itens visíveis antes de "Ver todas"


def painel(titulo):
    f = QFrame()
    f.setObjectName("painel")
    v = QVBoxLayout(f)
    v.setContentsMargins(16, 14, 16, 14)
    v.setSpacing(8)
    v.addWidget(rotulo(titulo, "secao"))
    corpo = QVBoxLayout()
    v.addLayout(corpo)
    return f, v, corpo


def limpar(layout):
    while layout.count():
        w = layout.takeAt(0).widget()
        if w:
            w.deleteLater()


def msg(layout, texto):
    l = rotulo(texto, "corpo", "mut", quebra=True)
    layout.addWidget(l)


def link(texto, fn):
    """Botão com cara de link. Textos longos (títulos de tarefa) cortam com "…" em vez de alargar a tela."""
    b = BotaoElidido(texto)
    b.setObjectName("link")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(lambda _=False: fn())
    return b


def dias_txt(n):
    return f"{n} dia" if n == 1 else f"{n} dias"


class Cartao(CartaoCor):
    """Cartão-resumo tingido na cor do indicador (Início): ícone + título na cor, número e texto de apoio."""

    def __init__(self, titulo, cor, simbolo):
        fundo, borda = QColor(cor), QColor(cor)
        fundo.setAlpha(28)
        borda.setAlpha(90)
        super().__init__(fundo=fundo, borda=borda, raio=12)
        v = QVBoxLayout(self)
        cab = QHBoxLayout()
        cab.setSpacing(6)
        cab.addWidget(RotuloIcone(simbolo, cor, 16))  # `simbolo` = chave de ícone (tema/icones.py)
        cab.addWidget(rotulo(titulo, "corpo", tom_de(cor), "medio"))
        cab.addStretch()
        v.addLayout(cab)
        self.valor = rotulo("0", "numero")
        self.sub = rotulo("", "corpo", "mut")
        for w in (self.valor, self.sub):
            v.addWidget(w)

    def definir(self, valor, sub):
        self.valor.setText(str(valor))
        self.sub.setText(sub)


class CardTarefa(CartaoCor):
    """Cartão clicável de uma tarefa (colunas e painéis). Superfície desenhada: cor da barra = disciplina/categoria."""
    clicado = Signal()

    def __init__(self, fundo=None, borda=None, barra=None, larg_barra=3, raio=10):
        super().__init__(fundo=fundo, borda=borda, barra=barra, larg_barra=larg_barra, raio=raio, realce=P["hoje"], focavel=True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit()


MESES_ABREV = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def pl(n, s, p):
    return f"{n} {s if n == 1 else p}"


def flat(b):
    """Botão discreto só com ícone (menu ⋮, ações rápidas): variante "fantasma" da folha de estilo."""
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setProperty("variante", "fantasma")
    return b


def _pill(texto, cor, tam=None):
    """Etiqueta compacta (prioridade/status/atraso). Se o espaço acabar, corta com "…" em vez de vazar do cartão."""
    return Pilula(texto, cor, altura=18, papel="legenda", forte=True)


def _quadro(icone, cor, tam=34):
    """Ícone Phosphor (chave de tema/icones.py) num quadrado com fundo na cor."""
    return quadro(icone, cor, tam, raio=10)


def _sem_compressao(w):
    """O widget nunca fica menor que o próprio sizeHint na vertical (era a causa dos cartões esmagados)."""
    w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
    return w

