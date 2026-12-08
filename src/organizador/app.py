import sys

from PySide6.QtWidgets import QApplication

from organizador.contexto import Contexto
from organizador.ui.componentes.acessibilidade import instalar as instalar_acessibilidade
from organizador.ui.janela_principal import JanelaPrincipal
from organizador.ui.tema.tema import QSS


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)  # folha de estilo única, aplicada uma vez antes da primeira janela
    instalar_acessibilidade(app)
    ctx = Contexto()
    janela = JanelaPrincipal(ctx)
    janela.show()
    code = app.exec()
    ctx.fechar()
    sys.exit(code)
