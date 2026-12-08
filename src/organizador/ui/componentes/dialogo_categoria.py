from PySide6.QtCore import Slot
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QTextEdit, QVBoxLayout)

from organizador.servicos.cadastro_servico import CadastroErro
from organizador.ui.componentes.icones import com_icone, qicone
from organizador.ui.componentes.seletores_cadastro import SeletorCor, SeletorIcone
from organizador.ui.tema import disciplinas_visual as V
from organizador.ui.tema.paleta import P


class DialogoCategoria(QDialog):
    def __init__(self, c=None, parent=None):
        super().__init__(parent)
        c = c or {}
        self.setWindowTitle("Editar categoria" if c.get("id") else "Nova categoria")
        self.setMinimumWidth(460)
        self.nome = QLineEdit(c.get("nome") or "")
        self.nome.setPlaceholderText("Ex.: Lista de exercícios")
        self.cor = SeletorCor(c.get("cor"))
        self.icone = SeletorIcone(V.ICONES_CATEGORIA, c.get("icone"), self.cor.valor())
        self.cor.mudou.connect(self.icone.cor)
        self.desc = QTextEdit(c.get("descricao") or "")
        self.desc.setPlaceholderText("Opcional")
        self.desc.setFixedHeight(70)
        f = QFormLayout(self)
        for rot, w in (("Nome *", self.nome), ("Cor", self.cor), ("Ícone", self.icone), ("Descrição", self.desc)):
            f.addRow(rot, w)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    @Slot()

    def accept(self):
        if not self.nome.text().strip():
            QMessageBox.warning(self, "Categoria", "Informe o nome da categoria.")
            return
        if not self.cor.hex_valido():
            QMessageBox.warning(self, "Categoria", "Cor inválida. Use o formato #RRGGBB ou escolha uma cor da paleta.")
            return
        super().accept()

    def dados(self):
        return dict(nome=self.nome.text(), cor=self.cor.valor(), icone=self.icone.valor(), descricao=self.desc.toPlainText())


def salvar_categoria(ctx, parent, c=None):
    """Abre o formulário e grava via serviço; repete se o nome já existir. Devolve o id salvo ou None se cancelou."""
    dados = c
    while True:
        d = DialogoCategoria(dados, parent)
        if not d.exec():
            return None
        novo = d.dados()
        try:
            if c and c.get("id"):
                ctx.cadastros.editar_categoria(c["id"], **novo)
                return c["id"]
            return ctx.cadastros.criar_categoria(**novo)
        except CadastroErro as e:
            QMessageBox.warning(parent, "Categoria", str(e))
            dados = dict(novo, id=(c or {}).get("id"))


def remover_categoria(ctx, parent, c):
    """Confirma e remove SÓ a categoria; as tarefas ficam, sem categoria. Devolve True se removeu."""
    dep = ctx.cadastros.dependencias_categoria(c["id"])
    n = dep["tarefas"] + dep["lixeira"]
    aviso = (f"“{c['nome']}” está em {n} tarefa(s). Elas NÃO serão apagadas: apenas ficarão sem categoria.\n\n" if n else "")
    r = QMessageBox.question(parent, "Remover categoria", f"{aviso}Remover a categoria “{c['nome']}”?")
    if r != QMessageBox.StandardButton.Yes:
        return False
    ctx.cadastros.remover_categoria(c["id"])
    return True


class DialogoGerenciarCategorias(QDialog):
    """Gerencia as categorias de TAREFA (não mexe nas categorias do Calendário). `abrir_tarefas` guarda o id escolhido em
    'Ver tarefas' para a página abrir a aba Tarefas filtrada."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx, self.abrir_tarefas, self._ids = ctx, None, []
        self.setWindowTitle("Gerenciar categorias")
        self.setMinimumSize(460, 380)
        self.lista = QListWidget()
        self.lista.currentRowChanged.connect(lambda *_: self._habilitar())
        self.lista.itemDoubleClicked.connect(lambda *_: self._editar())
        self.vazio = QLabel("Nenhuma categoria cadastrada.")
        self.b_nova, self.b_edit = com_icone(QPushButton("Nova"), "novo", P["sobre_acao"]), com_icone(QPushButton("Editar"), "editar", P["tx"])
        self.b_ver, self.b_rem = QPushButton("Ver tarefas"), QPushButton("Remover")
        self.b_nova.setObjectName("principal")
        self.b_nova.clicked.connect(lambda _=False: self._nova())
        self.b_edit.clicked.connect(lambda _=False: self._editar())
        self.b_ver.clicked.connect(lambda _=False: self._ver())
        self.b_rem.clicked.connect(lambda _=False: self._remover())
        h = QHBoxLayout()
        for b in (self.b_nova, self.b_edit, self.b_ver, self.b_rem):
            h.addWidget(b)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Categorias usadas para organizar tarefas. Remover uma categoria nunca apaga tarefas."))
        v.addWidget(self.vazio)
        v.addWidget(self.lista, 1)
        v.addLayout(h)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(lambda _=False: self.accept())
        v.addWidget(fechar)
        self._recarregar()

    def _recarregar(self, escolher=None):
        cs = self.ctx.cadastros.listar_categorias()
        self._ids = [c["id"] for c in cs]
        self.lista.clear()
        for c in cs:
            self.lista.addItem(QListWidgetItem(qicone(V.icone(c["icone"], V.ICONE_PADRAO_CATEGORIA), c["cor"], 18),
                                               f"{c['nome']}   ·   {V.texto_tarefas(c['n_tarefas'])}"))
        self.vazio.setVisible(not cs)
        if cs:
            self.lista.setCurrentRow(self._ids.index(escolher) if escolher in self._ids else 0)
        self._habilitar()

    def _atual(self):
        i = self.lista.currentRow()
        return self.ctx.categorias.obter(self._ids[i]) if 0 <= i < len(self._ids) else None

    def _habilitar(self):
        c = self._atual()
        for b in (self.b_edit, self.b_ver, self.b_rem):
            b.setEnabled(c is not None)

    def _nova(self):
        i = salvar_categoria(self.ctx, self)
        if i:
            self._recarregar(i)

    def _editar(self):
        c = self._atual()
        if c:
            i = salvar_categoria(self.ctx, self, c)
            if i:
                self._recarregar(i)

    def _ver(self):
        c = self._atual()
        if c:
            self.abrir_tarefas = c["id"]
            self.accept()

    def _remover(self):
        c = self._atual()
        if c and remover_categoria(self.ctx, self, c):
            self._recarregar()
