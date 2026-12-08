from PySide6.QtGui import QColor

from organizador.ui.tema.paleta import COR_PRIO, COR_STATUS  # noqa: F401  (reexportados: uma só definição no app)


def rgba(cor, alfa):
    q = QColor(cor)
    return f"rgba({q.red()},{q.green()},{q.blue()},{alfa})"


def etiqueta(texto, cor, elidir=False, largura_max=None, icone=None):
    """Etiqueta colorida (desenhada: ver componentes/base.Pilula). Sempre encolhe cortando com "…" quando falta
    espaço; `elidir` fica por compatibilidade."""
    from organizador.ui.componentes.base import Pilula
    p = Pilula(texto, cor, altura=22, icone=icone, papel="legenda", forte=False, alfa_fundo=40, alfa_borda=110)
    if largura_max:
        p.setMaximumWidth(largura_max)
    return p
