"""Desenha os ícones Phosphor (SVG em `ui/icones/`) na cor e no tamanho pedidos.

Uso: `pixmap("tarefas", "#94A3B8", 16)`, `qicone("lixeira", cor)`, `RotuloIcone("foco", cor, 20)` ou
`com_icone(botao, "iniciar", cor)`. A chave pode ser uma das chaves de `tema/icones.py` (ICONE) ou o nome de um
arquivo Phosphor. Os SVGs usam `currentColor`; aqui ele é trocado pela cor antes de renderizar (resultado em cache)."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel

from organizador.ui.tema.icones import ICONE

PASTA = Path(__file__).resolve().parent.parent / "icones"


def arquivo(chave):
    nome = ICONE.get(chave, chave)
    p = PASTA / f"{nome}.svg"
    if not p.exists():
        raise KeyError(f"Ícone desconhecido: {chave}")
    return p


@lru_cache(maxsize=None)
def _svg(chave):
    return arquivo(chave).read_text(encoding="utf-8")


@lru_cache(maxsize=512)
def _render(chave, cor, tam, escala):
    dados = _svg(chave).replace("currentColor", cor)
    r = QSvgRenderer(QByteArray(dados.encode("utf-8")))
    lado = max(1, round(tam * escala))
    pm = QPixmap(lado, lado)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r.render(p)
    p.end()
    pm.setDevicePixelRatio(escala)
    return pm


def _escala():
    app = QGuiApplication.instance()
    tela = app.primaryScreen() if app else None
    return tela.devicePixelRatio() if tela else 1.0


def pixmap(chave, cor, tam=16):
    """Pixmap nítido também em telas com escala (125%, 150%...)."""
    return _render(chave, str(cor), int(tam), float(_escala()))


def qicone(chave, cor, tam=16, cor_ativa=None):
    """QIcon para botões, itens de lista e combos. `cor_ativa` = cor quando o item está selecionado."""
    ic = QIcon()
    ic.addPixmap(pixmap(chave, cor, tam), QIcon.Mode.Normal)
    ic.addPixmap(pixmap(chave, cor_ativa or cor, tam), QIcon.Mode.Selected)
    ic.addPixmap(pixmap(chave, cor_ativa or cor, tam), QIcon.Mode.Active)
    return ic


def com_icone(botao, chave, cor, tam=16):
    """Coloca o ícone num QPushButton/QToolButton (o texto continua o do botão). O Qt deixa só ~4 px entre ícone e
    texto; um espaço do lado do ícone dá o respiro (à direita do texto quando o botão é da direita para a esquerda)."""
    botao.setIcon(qicone(chave, cor, tam))
    botao.setIconSize(QSize(tam, tam))
    t = botao.text().strip()
    if t:
        rtl = botao.layoutDirection() == Qt.LayoutDirection.RightToLeft
        botao.setText(f"{t} " if rtl else f" {t}")
    return botao


def quadro(chave, cor, lado=38, raio=None, fundo_alfa=34):
    """Ícone num quadrado arredondado com fundo translúcido na cor (desenhado; ver componentes/base.py)."""
    from organizador.ui.componentes.base import QuadroIcone  # import local: base usa este módulo
    return QuadroIcone(chave, cor, lado, raio=raio, alfa=fundo_alfa)


class RotuloIcone(QLabel):
    """QLabel que mostra só o ícone. `definir()` troca ícone/cor sem recriar o widget."""

    def __init__(self, chave, cor, tam=16, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.definir(chave, cor, tam)

    def definir(self, chave, cor, tam=None):
        self._tam = tam or getattr(self, "_tam", 16)
        self.setPixmap(pixmap(chave, cor, self._tam))


def icone_texto(chave, texto, cor, tam=14, papel="apoio", peso=None, espaco=5):
    """Ícone seguido de texto curto na mesma linha (ex.: prazo, hora). Devolve (widget, rótulo do texto).
    A cor do texto vem da folha de estilo pelo tom correspondente à cor (cores da paleta)."""
    from PySide6.QtWidgets import QHBoxLayout, QWidget
    from organizador.ui.componentes.base import texto as _texto, tom_de
    w = QWidget()
    w.setProperty("sup", "transparente")
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(espaco)
    ic = RotuloIcone(chave, cor, tam)
    ic.setFixedSize(tam, tam)
    h.addWidget(ic)
    t = _texto(texto, papel, tom_de(cor) or "normal", peso)
    h.addWidget(t)
    h.addStretch()
    return w, t
