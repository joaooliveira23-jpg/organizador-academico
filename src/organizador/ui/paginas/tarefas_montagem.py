"""Construção dos layouts da tela (tarefas): cabeçalho, barras, painéis e a adaptação ao tamanho da janela.
Mixin usado por PaginaTarefas; os métodos aqui só montam widgets e não leem o banco."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QMenu, QPushButton, QScrollArea,
                               QSizePolicy, QToolButton, QVBoxLayout, QWidget)
from organizador.ui.componentes.base import CabecalhoTela, Pilula, rotulo
from organizador.ui.componentes.dialogo_tarefa import PRIO, STATUS
from organizador.ui.componentes.icones import com_icone, qicone
from organizador.ui.tema import tarefas_visual as T
from organizador.ui.tema.paleta import P
from organizador.ui.tema.semana_visual import COR_PRIO, S
from organizador.ui.paginas.tarefas_componentes import _quadro


class MontagemTarefas:
    # ================= construção =================
    def _cabecalho(self):
        w = QWidget()
        self.cab = QGridLayout(w)
        self.cab.setContentsMargins(0, 0, 0, 0)
        self.cab.setHorizontalSpacing(14)
        self.cab.setVerticalSpacing(10)
        self.bloco_tit = CabecalhoTela("tarefas", "Tarefas", "Organize, filtre e acompanhe suas pendências.")
        self.sub = self.bloco_tit.sub
        # painel único com quatro indicadores separados por divisórias
        self.ind = QFrame()
        self.ind.setProperty("sup", "painel")
        hi = QHBoxLayout(self.ind)
        hi.setContentsMargins(8, 6, 8, 6)
        hi.setSpacing(0)
        self.ind_num = {}
        for n, (k, rot, simb, cor) in enumerate((("total", "Total", "total", S["tx2"]), ("concluidas", "Concluídas", "concluidas", S["ok"]),
                                                 ("pendentes", "Pendentes", "pendentes", S["acao"]), ("atrasadas", "Atrasadas", "atrasada", P["perigo"]))):
            if n:
                d = QFrame()
                d.setObjectName("sepV")
                d.setFixedWidth(1)
                hi.addWidget(d)
            c = QWidget()
            hc = QHBoxLayout(c)
            hc.setContentsMargins(12, 2, 12, 2)
            hc.setSpacing(9)
            hc.addWidget(_quadro(simb, cor, 32, True))
            vv = QVBoxLayout()
            vv.setSpacing(0)
            num = rotulo("0", "indicador")
            lb = rotulo(rot, "legenda", "mut")
            vv.addWidget(num)
            vv.addWidget(lb)
            hc.addLayout(vv)
            self.ind_num[k] = num
            hi.addWidget(c)
        self.b_nova = com_icone(QPushButton("Nova tarefa"), "novo", P["sobre_acao"])
        self.b_nova.setObjectName("principal")
        self.b_nova.setMinimumHeight(40)
        self.b_nova.setShortcut("Ctrl+N")
        self.b_nova.setToolTip("Nova tarefa (Ctrl+N)")
        self.b_nova.clicked.connect(lambda _=False: self._nova())
        self._cab_2l = None
        self._cab_layout(False)
        return w

    def _cab_layout(self, duas):
        if duas == self._cab_2l:
            return
        self._cab_2l = duas
        while self.cab.count():
            self.cab.takeAt(0)
        if duas:
            self.cab.addWidget(self.bloco_tit, 0, 0)
            self.cab.addWidget(self.b_nova, 0, 1)
            self.cab.addWidget(self.ind, 1, 0, 1, 2)
            self.cab.setColumnStretch(0, 1)
            self.cab.setColumnStretch(1, 0)
        else:
            self.cab.addWidget(self.bloco_tit, 0, 0)
            self.cab.addWidget(self.ind, 0, 1)
            self.cab.addWidget(self.b_nova, 0, 2)
            self.cab.setColumnStretch(0, 1)
            self.cab.setColumnStretch(1, 0)
            self.cab.setColumnStretch(2, 0)

    def _navegacao(self):
        h = QHBoxLayout()
        h.setSpacing(8)
        self.b_rapido = {}
        for k, rot, simb, cor in T.RAPIDOS:
            b = QPushButton()
            b.setCheckable(True)
            b.setMinimumHeight(36)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=k: self._set_rapido(k))
            self.b_rapido[k] = b
            h.addWidget(b)
        h.addStretch()
        self.b_ordem = QToolButton()
        self.b_ordem.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.b_ordem.setMinimumHeight(36)
        m = QMenu(self.b_ordem)
        for k, rot in T.ORDENS:
            m.addAction(rot, lambda *_, k=k: self._set_ordem(k))
        self.b_ordem.setMenu(m)
        self.b_lixeira = com_icone(QPushButton("Lixeira"), "lixeira", S["tx"])
        self.b_lixeira.setCheckable(True)
        self.b_lixeira.setMinimumHeight(36)
        self.b_lixeira.setToolTip("Ver tarefas na lixeira")
        self.b_lixeira.toggled.connect(lambda *_: self._mudou_filtro())
        h.addWidget(self.b_ordem)
        h.addWidget(self.b_lixeira)
        return h

    def _filtros(self):
        w = QWidget()
        self.fg = QGridLayout(w)
        self.fg.setContentsMargins(0, 0, 0, 0)
        self.fg.setHorizontalSpacing(10)
        self.fg.setVerticalSpacing(8)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar por título, disciplina ou descrição...")
        self.busca.setClearButtonEnabled(True)
        self.busca.addAction(qicone("buscar", S["tx2"]), QLineEdit.ActionPosition.LeadingPosition)
        self.f_disc, self.f_prio, self.f_status = QComboBox(), QComboBox(), QComboBox()
        self.f_prio.addItem(qicone("prioridade", S["tx2"]), "Qualquer prioridade", None)
        for n, v in PRIO:
            self.f_prio.addItem(qicone("prioridade", COR_PRIO[v]), n, v)
        self.f_status.addItem(qicone("pendentes", S["tx2"]), "Qualquer status", None)
        for n, v in STATUS:
            self.f_status.addItem(qicone(T.ICONE_STATUS[v], T.COR_STATUS[v]), n, v)
        for x in (self.busca, self.f_disc, self.f_prio, self.f_status):
            x.setMinimumHeight(38)
        self.busca.textChanged.connect(lambda *_: self._mudou_filtro())
        self.f_disc.currentIndexChanged.connect(lambda *_: self._mudou_filtro())
        self.f_prio.currentIndexChanged.connect(lambda *_: self._mudou_filtro())
        self.f_status.currentIndexChanged.connect(lambda *_: self._status_escolhido())
        # só aparece quando há filtro por categoria; clique (ou Espaço/Enter) remove o filtro
        self.chip_cat = Pilula("Categoria", S["tx2"], altura=30, papel="apoio", forte=True, clicavel=True, icone_fim="fechar")
        self.chip_cat.setToolTip("Remover filtro de categoria")
        self.chip_cat.clicado.connect(self._limpar_categoria)
        self.chip_cat.hide()
        self._fl_2l = None
        self._filtro_layout(False)
        return w

    def _filtro_layout(self, duas):
        if duas == self._fl_2l:
            return
        self._fl_2l = duas
        while self.fg.count():
            self.fg.takeAt(0)
        if duas:  # pesquisa em cima, três filtros embaixo
            self.fg.addWidget(self.busca, 0, 0, 1, 3)
            for c, x in enumerate((self.f_disc, self.f_prio, self.f_status)):
                self.fg.addWidget(x, 1, c)
            for c, s in enumerate((1, 1, 1)):
                self.fg.setColumnStretch(c, s)
            self.fg.addWidget(self.chip_cat, 2, 0, 1, 3, Qt.AlignmentFlag.AlignLeft)
        else:  # 42 / 20 / 20 / 18
            for c, (x, s) in enumerate(((self.busca, 42), (self.f_disc, 20), (self.f_prio, 20), (self.f_status, 18))):
                self.fg.addWidget(x, 0, c)
                self.fg.setColumnStretch(c, s)
            self.fg.addWidget(self.chip_cat, 1, 0, 1, 4, Qt.AlignmentFlag.AlignLeft)

    def _lista(self):
        self.rol = QScrollArea()
        self.rol.setWidgetResizable(True)
        self.rol.setFrameShape(QFrame.Shape.NoFrame)
        self.rol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.corpo = QWidget()
        self.lista = QVBoxLayout(self.corpo)
        self.lista.setContentsMargins(0, 0, 6, 0)
        self.lista.setSpacing(7)
        self.rol.setWidget(self.corpo)
        return self.rol

    def _barra(self):
        f = QFrame()
        f.setProperty("sup", "painel")
        f.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.barra_l = QHBoxLayout(f)
        self.barra_l.setContentsMargins(14, 8, 14, 8)
        self.barra_l.setSpacing(8)
        self.lbl_sel = rotulo("", "compacto", "mut")
        self.barra_l.addWidget(self.lbl_sel)
        self.barra_l.addStretch()
        self.b_acao = {}
        for k, txt, icone, grupo in (("editar", "Editar", "editar", "n"), ("alternar", "Concluir", "concluir", "n"),
                                     ("adiar", "Adiar 1 dia", "adiar", "n"), ("duplicar", "Duplicar", "duplicar", "n"),
                                     ("lixeira", "Mover para lixeira", "lixeira", "n"), ("restaurar", "Restaurar", "restaurar", "l"),
                                     ("excluir", "Excluir definitivamente", "fechar", "l")):
            b = com_icone(QPushButton(txt), icone, P["perigo"] if k == "excluir" else S["tx"])
            b.setMinimumHeight(36)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=k: self._executar(k))
            self.b_acao[k] = (b, grupo)
            self.barra_l.addWidget(b)
        self.barra_l.addStretch()
        return f

    # ================= responsividade =================
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._adaptar()

    def _adaptar(self):
        w = max(self.width(), 1)
        mh, mv, sp = T.margens(w)
        self.v.setContentsMargins(mh, mv, mh, mv - 2)
        self.v.setSpacing(sp)
        self._cab_layout(T.cabecalho_em_duas_linhas(w))
        self._filtro_layout(T.filtros_em_duas_linhas(w))
        self.sub.setVisible(w >= 700)
        est = (T.camada(w), T.cartao_duas_linhas(w))
        if self._pronto and est != self._est:  # só o formato do cartão muda o conteúdo
            self._est = est
            self._renderizar()
        self._est = est
