"""Ajustes de teclado e leitor de tela aplicados ao app inteiro (instalados uma vez em app.py).

- Botões recebem foco pelo Tab, mas não ao clicar com o mouse: assim o realce de foco (folha de estilo) aparece só para
  quem navega pelo teclado e não fica "preso" no último botão clicado.
- Botões só com ícone ganham nome acessível a partir do tooltip (o leitor de tela anuncia "Ações da tarefa", não nada).
"""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractButton, QLineEdit


class FocoTeclado(QObject):
    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.Type.Polish, QEvent.Type.ToolTipChange) and isinstance(obj, QAbstractButton):
            if t == QEvent.Type.Polish and obj.focusPolicy() == Qt.FocusPolicy.StrongFocus:
                obj.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            if not obj.text().strip() and not obj.accessibleName():
                if obj.toolTip():
                    obj.setAccessibleName(obj.toolTip().split("\n")[0])
                elif isinstance(obj.parent(), QLineEdit):  # botão "x" interno do campo de busca
                    obj.setAccessibleName("Limpar campo")
        return False


def instalar(app):
    filtro = FocoTeclado(app)
    app.installEventFilter(filtro)
    return filtro
