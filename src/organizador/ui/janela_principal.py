from datetime import date

from PySide6.QtCore import QSize, Qt, QTimer, Slot
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QStackedWidget,
                               QVBoxLayout, QWidget)

from organizador.ui.componentes.icones import qicone
from organizador.ui.paginas.cadastros import PaginaCadastros
from organizador.ui.paginas.calendario import PaginaCalendario
from organizador.ui.paginas.config import PaginaConfig
from organizador.ui.paginas.estatisticas import PaginaEstatisticas
from organizador.ui.paginas.foco import PaginaFoco
from organizador.ui.paginas.grupo import PaginaGrupo
from organizador.ui.paginas.inicio import PaginaInicio
from organizador.ui.paginas.semana import PaginaSemana
from organizador.ui.paginas.tarefas import PaginaTarefas
from organizador.ui.tema.tema import C

# (ícone, nome, índice da página; None = ainda não implementado — fica fora do menu até existir)
MENU = [("PRINCIPAL", [("inicio", "Início", 0), ("tarefas", "Tarefas", 1), ("semana", "Minha Semana", 2),
                       ("calendario", "Calendário", 6), ("rotina", "Rotina semanal", None)]),
        ("ACADÊMICO", [("disciplinas", "Disciplinas", 3), ("projetos", "Projetos", None), ("metas", "Metas", None)]),
        ("PRODUTIVIDADE", [("foco", "Foco", 5), ("estatisticas", "Estatísticas", 7), ("notas", "Notas", None)]),
        ("COLABORAÇÃO", [("grupo", "Estudos em Grupo", 8)]),
        ("SISTEMA", [("config", "Configurações", 4)])]
MOSTRAR_EM_BREVE = False  # True volta a listar os módulos planejados (desabilitados, com "em breve")


class JanelaPrincipal(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.setWindowTitle("Organizador Acadêmico")
        self.resize(1280, 780)
        self.setMinimumSize(900, 600)
        self.pilha = QStackedWidget()
        self.paginas = [PaginaInicio(ctx, self.navegar), PaginaTarefas(ctx, self.navegar), PaginaSemana(ctx, self.navegar), PaginaCadastros(ctx, self.abrir_tarefas),
                        PaginaConfig(ctx, self.recarregar), PaginaFoco(ctx),
                        PaginaCalendario(ctx, self.abrir_semana), PaginaEstatisticas(ctx), PaginaGrupo(ctx, self.navegar)]
        for p in self.paginas:
            self.pilha.addWidget(p)
        self.menu = QListWidget()
        self.menu.setObjectName("menu")
        self.menu.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.menu.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.menu.setIconSize(QSize(18, 18))
        self.alvo = {}
        for grupo, itens in MENU:
            cab = QListWidgetItem(grupo)
            cab.setFlags(Qt.ItemFlag.NoItemFlags)
            f = cab.font()
            f.setPointSize(8)
            f.setBold(True)
            cab.setFont(f)
            cab.setForeground(QColor(C["mut"]))
            cab.setSizeHint(QSize(0, 34))
            self.menu.addItem(cab)
            for icone, nome, pg in itens:
                if pg is None and not MOSTRAR_EM_BREVE:
                    continue
                it = QListWidgetItem(qicone(icone, C["mut"], 18, cor_ativa="#FFFFFF"), nome + ("" if pg is not None else "   · em breve"))
                if pg is None:
                    it.setFlags(Qt.ItemFlag.NoItemFlags)
                    it.setForeground(QColor(C["mut"]))
                    it.setToolTip("Planejado: este módulo ainda não foi implementado.")
                else:
                    self.alvo[self.menu.count()] = pg
                self.menu.addItem(it)
        marca = QLabel("Organizador\nAcadêmico")
        marca.setObjectName("marca")
        marca.setContentsMargins(16, 18, 0, 8)
        self.lateral = lateral = QWidget()
        lateral.setObjectName("lateral")
        lateral.setFixedWidth(210)
        vl = QVBoxLayout(lateral)
        vl.setContentsMargins(0, 0, 0, 8)
        vl.addWidget(marca)
        vl.addWidget(self.menu)
        corpo = QWidget()
        h = QHBoxLayout(corpo)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(lateral)
        h.addWidget(self.pilha, 1)
        self.setCentralWidget(corpo)
        self.menu.currentRowChanged.connect(self._ir)
        self.paginas[5].imersivo.connect(lambda on: self.lateral.setVisible(not on))  # modo imersivo esconde o menu
        self.menu.setCurrentRow(min(self.alvo))
        self.ctx = ctx
        for p in self.paginas:
            self._rastreia(p)
        self._agendado = False
        for ev in ("tarefa_alterada", "sessao_alterada", "tarefa_selecionada", "evento_alterado", "cadastro_alterado"):
            ctx.eventos.ouvir(ev, self._mudou)
        self._atalhos()
        self.relogio = QTimer(self)  # sempre ativo: o timer do foco não depende da aba aberta
        self.relogio.timeout.connect(self._tick)
        self.relogio.start(1000)

    def _atalhos(self):
        """Teclado: Ctrl+1…9 trocam de tela (na ordem do menu) e Ctrl+F vai para a busca da tela atual.
        Ctrl+N (nova tarefa/evento) fica no botão principal de cada tela."""
        self.menu.setAccessibleName("Menu principal")
        for n, linha in enumerate(sorted(self.alvo), 1):
            atalho = QShortcut(QKeySequence(f"Ctrl+{n}"), self)
            atalho.activated.connect(lambda l=linha: self.menu.setCurrentRow(l))
            it = self.menu.item(linha)
            it.setToolTip(f"{it.text()} (Ctrl+{n})")
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self._buscar)

    @Slot()
    def _buscar(self):
        p = self.paginas[self.pilha.currentIndex()]
        b_alterna = getattr(p, "b_busca", None)  # Calendário: a busca fica escondida atrás de um botão
        if b_alterna is not None and not b_alterna.isChecked():
            b_alterna.setChecked(True)
        campo = getattr(p, "busca", None)
        if campo is not None and campo.isVisible():
            campo.setFocus(Qt.FocusReason.ShortcutFocusReason)
            campo.selectAll()

    def _rastreia(self, p):
        """Memoriza em cada tela a versão dos eventos vista na última atualização (evita recarga duplicada)."""
        orig = p.atualizar

        def atualizar(*_):
            orig()
            p._v = self.ctx.eventos.versao

        p.atualizar, p._v = atualizar, -1

    def _mudou(self, *_):
        if not self._agendado:  # junta vários eventos seguidos em uma única atualização
            self._agendado = True
            QTimer.singleShot(0, self._refresh)

    def _refresh(self):
        self._agendado = False
        p = self.paginas[self.pilha.currentIndex()]
        if p._v != self.ctx.eventos.versao:  # a tela visível ainda não viu a mudança mais recente
            p.atualizar()

    @Slot()

    def _tick(self):
        ev = self.ctx.foco.tick()
        foco = self.paginas[5]
        if ev:
            QApplication.beep()
            self.statusBar().showMessage("Sessão concluída — veja a aba Foco.", 10000)
            if self.pilha.currentIndex() == 2:
                foco.concluiu(ev)  # pergunta sobre concluir a tarefa na própria Minha Semana
            else:
                foco.ao_concluir(ev)
        atual = self.pilha.currentIndex()
        if atual == 5:
            foco.refrescar()

    @Slot(int)

    def _ir(self, linha):
        pg = self.alvo.get(linha)
        if pg is not None:
            self.lateral.setVisible(True)
            self.pilha.setCurrentIndex(pg)
            self.paginas[pg].atualizar()

    def abrir_semana(self, data):
        """Usado pelo Calendário: abre a Minha Semana na semana da data (a tarefa é editada lá, no registro original)."""
        self.paginas[2].ref = date.fromisoformat(data)
        self.navegar(2)

    def navegar(self, pg, status=None):
        """Usado pela tela Início: vai para a página (com o menu sincronizado) e, se pedido, filtra as tarefas."""
        if status is not None:
            self.paginas[1].filtrar(status)
        self.menu.setCurrentRow(next(r for r, p in self.alvo.items() if p == pg))

    def abrir_tarefas(self, disciplina_id, categoria_id=None):
        """Usado pela aba Disciplinas: abre Tarefas já filtrada por disciplina e/ou categoria."""
        self.paginas[1].filtrar_disciplina_categoria(disciplina_id, categoria_id)
        self.menu.setCurrentRow(next(r for r, p in self.alvo.items() if p == 1))

    def recarregar(self):
        for p in self.paginas:
            p.atualizar()
