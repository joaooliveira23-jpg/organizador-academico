"""Diálogos do Estudos em Grupo: criar/editar sala, entrar com convite, gerar convite, mostrar o código e escolher
o que compartilhar. Só coletam e validam dados; quem fala com o servidor é a tela (em segundo plano)."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QVBoxLayout)

from organizador.grupo.backend.base import ErroDados, Permissoes
from organizador.grupo.salas import COR_PADRAO, ICONE_PADRAO, USOS, VALIDADES, normalizar_codigo, validar_sala
from organizador.ui.componentes.base import marcar, rotulo
from organizador.ui.componentes.seletores_cadastro import SeletorCor, SeletorIcone
from organizador.ui.tema import disciplinas_visual as V

# O que cada interruptor compartilha, em linguagem simples (ordem da tela)
ITENS_PRIVACIDADE = (
    ("tempo_total", "Tempo total de estudo", "Quanto você estudou por dia e por semana, somando todas as disciplinas."),
    ("tempo_disciplina", "Tempo por disciplina", "O tempo separado por disciplina."),
    ("tarefas_qtd", "Quantidade de tarefas concluídas", "Só o número. Os nomes das tarefas nunca saem do computador."),
    ("status_estudo", "Status \"estudando agora\"", "Aparece para os colegas enquanto o Foco estiver rodando."),
    ("metas", "Meta semanal", "Sua meta de horas e quanto dela você já cumpriu."),
    ("ranking", "Participar do ranking", "Seu nome entra no ranking da sala. Você pode sair a qualquer momento."),
)
NOMES_PRIVACIDADE = {k: nome for k, nome, _ in ITENS_PRIVACIDADE}


def resumo_compartilhado(p: Permissoes):
    ligados = [NOMES_PRIVACIDADE[k].lower() for k, v in p.como_dict().items() if v]
    if not ligados:
        return "Você não compartilha nada nesta sala."
    return "Você compartilha: " + ", ".join(ligados) + "."


def _botoes(dialogo, ok_txt):
    bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    bb.button(QDialogButtonBox.StandardButton.Ok).setText(ok_txt)
    bb.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
    bb.accepted.connect(dialogo.accept)
    bb.rejected.connect(dialogo.reject)
    return bb


class DialogoSala(QDialog):
    def __init__(self, sala=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar sala" if sala else "Criar sala")
        self.setMinimumWidth(480)
        self.nome = QLineEdit(sala.nome if sala else "")
        self.nome.setMaxLength(60)
        self.nome.setPlaceholderText("Ex.: Turma de Computação")
        self.desc = QLineEdit(sala.descricao if sala else "")
        self.desc.setMaxLength(200)
        self.desc.setPlaceholderText("Opcional. Ex.: revisão para a P2 de Estrutura de Dados")
        self.cor = SeletorCor(sala.cor if sala else COR_PADRAO)
        self.icone = SeletorIcone(V.ICONES_CATEGORIA, sala.icone if sala else ICONE_PADRAO, self.cor.valor())
        self.cor.mudou.connect(self.icone.cor)
        f = QFormLayout(self)
        for rot, w in (("Nome *", self.nome), ("Descrição", self.desc), ("Cor", self.cor), ("Ícone", self.icone)):
            f.addRow(rot, w)
        if not sala:
            f.addRow(rotulo("A sala é privada: só entra quem receber um código de convite seu.", "apoio", "mut",
                            quebra=True))
        f.addRow(_botoes(self, "Salvar" if sala else "Criar sala"))

    def dados(self):
        return validar_sala(self.nome.text(), self.desc.text(), self.icone.valor() or ICONE_PADRAO, self.cor.valor())

    def accept(self):
        try:
            self.dados()
        except ErroDados as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))
            return
        super().accept()


class DialogoEntrar(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Entrar com convite")
        self.setMinimumWidth(420)
        v = QVBoxLayout(self)
        v.addWidget(rotulo("Digite o código que você recebeu de quem criou a sala.", "corpo", quebra=True))
        self.codigo = QLineEdit()
        self.codigo.setPlaceholderText("ABCDE-FGHJK")
        self.codigo.setMaxLength(13)
        self.codigo.setMinimumHeight(40)
        self.codigo.setAccessibleName("Código do convite")
        v.addWidget(self.codigo)
        v.addWidget(rotulo("Maiúsculas, minúsculas e o hífen não fazem diferença.", "apoio", "mut"))
        v.addWidget(_botoes(self, "Entrar na sala"))

    def valor(self):
        return normalizar_codigo(self.codigo.text())

    def accept(self):
        try:
            self.valor()
        except ErroDados as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))
            return
        super().accept()


class DialogoNovoConvite(QDialog):
    def __init__(self, nome_sala, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Novo convite")
        self.setMinimumWidth(420)
        f = QFormLayout(self)
        f.addRow(rotulo(f"Convite para {nome_sala}", "secao"))
        self.validade = QComboBox()
        for d in VALIDADES:
            self.validade.addItem("1 dia" if d == 1 else f"{d} dias", d)
        self.validade.setCurrentIndex(VALIDADES.index(7))
        self.usos = QComboBox()
        for u in USOS:
            self.usos.addItem("1 pessoa" if u == 1 else f"até {u} pessoas", u)
        self.usos.setCurrentIndex(USOS.index(10))
        f.addRow("Vale por", self.validade)
        f.addRow("Pode ser usado por", self.usos)
        f.addRow(rotulo("Quem tiver o código entra na sala. Você pode revogá-lo a qualquer momento.", "apoio", "mut",
                        quebra=True))
        f.addRow(_botoes(self, "Gerar código"))

    def valores(self):
        return self.validade.currentData(), self.usos.currentData()


class DialogoCodigo(QDialog):
    def __init__(self, codigo, validade_dias, usos, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Código do convite")
        self.setMinimumWidth(420)
        v = QVBoxLayout(self)
        v.setSpacing(12)
        v.addWidget(rotulo("Envie este código para os colegas:", "corpo"))
        self.l_codigo = QLabel(codigo)
        self.l_codigo.setProperty("papel", "numero")
        self.l_codigo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.l_codigo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.l_codigo.setAccessibleName(f"Código do convite: {codigo}")
        v.addWidget(self.l_codigo)
        pessoas = "1 pessoa" if usos == 1 else f"até {usos} pessoas"
        dias = "1 dia" if validade_dias == 1 else f"{validade_dias} dias"
        v.addWidget(rotulo(f"Vale por {dias}, para {pessoas}. Depois de fechar esta janela o código não aparece de "
                           "novo (o servidor guarda só uma versão embaralhada dele).", "apoio", "mut", quebra=True))
        linha = QHBoxLayout()
        self.b_copiar = QPushButton("Copiar código")
        self.b_copiar.setObjectName("principal")
        self.b_copiar.setMinimumHeight(36)
        self.b_copiar.clicked.connect(lambda: self._copiar(codigo))
        fechar = QPushButton("Fechar")
        fechar.setMinimumHeight(36)
        fechar.clicked.connect(self.accept)
        linha.addWidget(self.b_copiar)
        linha.addStretch()
        linha.addWidget(fechar)
        v.addLayout(linha)

    def _copiar(self, codigo):
        QGuiApplication.clipboard().setText(codigo)
        self.b_copiar.setText("Copiado")


class DialogoPrivacidade(QDialog):
    def __init__(self, nome_sala, permissoes: Permissoes, primeira_vez=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("O que você compartilha")
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        v.setSpacing(10)
        v.addWidget(rotulo(f"O que você compartilha em {nome_sala}", "secao", quebra=True))
        intro = ("Tudo começa desligado. Só os membros desta sala veem o que você ligar, e você pode mudar depois "
                 "pelo botão O que compartilho.")
        if primeira_vez:
            intro = "Bem-vindo à sala. " + intro
        v.addWidget(rotulo(intro, "compacto", "mut", quebra=True))
        atual = permissoes.como_dict()
        self.caixas = {}
        for k, nome, desc in ITENS_PRIVACIDADE:
            cx = QCheckBox(nome)
            cx.setChecked(atual[k])
            cx.setAccessibleDescription(desc)
            self.caixas[k] = cx
            v.addWidget(cx)
            d = rotulo(desc, "apoio", "mut", quebra=True)
            d.setContentsMargins(28, 0, 0, 4)
            v.addWidget(d)
        notas = QCheckBox("Notas acadêmicas")
        notas.setEnabled(False)
        v.addWidget(notas)
        d = rotulo("Não fazem parte do Estudos em Grupo e nunca saem do seu computador.", "apoio", "mut", quebra=True)
        d.setContentsMargins(28, 0, 0, 4)
        v.addWidget(d)
        aviso = rotulo("Nesta versão suas escolhas ficam salvas. O envio dos resumos de estudo começa na próxima "
                       "versão e vai respeitar exatamente estas escolhas.", "apoio", quebra=True)
        marcar(aviso, tom="ambar")
        v.addWidget(aviso)
        v.addWidget(_botoes(self, "Salvar escolhas"))

    def valor(self):
        return Permissoes(**{k: cx.isChecked() for k, cx in self.caixas.items()})
