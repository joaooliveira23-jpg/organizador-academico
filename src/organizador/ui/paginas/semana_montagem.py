"""Construção dos layouts da tela (semana): cabeçalho, barras, painéis e a adaptação ao tamanho da janela.
Mixin usado por PaginaSemana; os métodos aqui só montam widgets e não leem o banco."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)
from organizador.ui.componentes.base import CabecalhoTela, rotulo, tom_de
from organizador.ui.componentes.graficos import Donut
from organizador.ui.componentes.icones import com_icone, qicone
from organizador.ui.tema import semana_visual as V
from organizador.ui.tema.semana_visual import COR_PRIO, S
from organizador.ui.tema.paleta import P
from organizador.ui.paginas.semana_componentes import NOME_PRIO, _quadro, _sem_compressao


class MontagemSemana:
    # ================= construção =================
    def _cabecalho(self):
        self.cab = CabecalhoTela("semana", "Minha Semana", "Planeje, acompanhe e priorize suas tarefas da semana.")
        self.sub = self.cab.sub
        ind = QFrame()
        ind.setProperty("sup", "painel")
        hi = QHBoxLayout(ind)
        hi.setContentsMargins(12, 6, 12, 6)
        hi.setSpacing(10)
        ok = _quadro("concluidas", S["ok"], 34)
        self.ind_txt = QWidget()
        self.ind_txt.setProperty("sup", "transparente")
        vi = QVBoxLayout(self.ind_txt)
        vi.setContentsMargins(0, 0, 0, 0)
        vi.setSpacing(0)
        self.ind_total = rotulo("", "corpo", peso="forte")
        self.ind_det = rotulo("", "apoio", "mut")
        vi.addWidget(self.ind_total)
        vi.addWidget(self.ind_det)
        self.donut = Donut(mini=True)  # gráfico verde, porcentagem real
        for w_ in (ok, self.ind_txt, self.donut):
            hi.addWidget(w_)
        nova = com_icone(QPushButton("Nova tarefa"), "novo", P["sobre_acao"])
        nova.setObjectName("principal")
        nova.setMinimumHeight(38)
        nova.setShortcut("Ctrl+N")
        nova.setToolTip("Nova tarefa (Ctrl+N)")
        nova.clicked.connect(lambda _=False: self._nova())
        self.cab.adicionar(ind, nova)
        return self.cab

    def _barra_nav(self):
        self.nav_w = QWidget()
        self.nav_g = QGridLayout(self.nav_w)
        self.nav_g.setContentsMargins(0, 0, 0, 0)
        self.nav_g.setHorizontalSpacing(10)
        self.nav_g.setVerticalSpacing(8)
        esq = QWidget()
        he = QHBoxLayout(esq)
        he.setContentsMargins(0, 0, 0, 0)
        he.setSpacing(8)
        self.periodo = QLabel()
        self.periodo.setObjectName("periodo")
        self.periodo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.periodo.setMinimumHeight(36)
        for ic, dias, dica in (("voltar", -7, "Semana anterior"), (None, 0, ""), ("avancar", 7, "Próxima semana")):
            if ic is None:
                he.addWidget(self.periodo)
                continue
            b = com_icone(QPushButton(), ic, S["tx"])
            b.setFixedSize(36, 36)
            b.setToolTip(dica)
            b.clicked.connect(lambda _=False, d=dias: self._mover(d))
            he.addWidget(b)
        hoje_b = com_icone(QPushButton("Esta semana"), "calendario", S["tx"])
        hoje_b.setMinimumHeight(36)
        hoje_b.setToolTip("Voltar à semana atual")
        hoje_b.clicked.connect(lambda _=False: self._mover(0))
        he.addWidget(hoje_b)
        he.addStretch()
        dir_ = QWidget()
        hd = QHBoxLayout(dir_)
        hd.setContentsMargins(0, 0, 0, 0)
        hd.setSpacing(8)
        self.f_disc, self.f_prio = QComboBox(), QComboBox()
        self.f_disc.setMinimumHeight(36)
        self.f_prio.setMinimumHeight(36)
        flag = qicone("prioridade", S["tx2"])
        self.f_prio.addItem(flag, "Todas as prioridades", None)
        for k, rot in NOME_PRIO.items():
            self.f_prio.addItem(qicone("prioridade", COR_PRIO[k]), f"Prioridade {rot.lower()}", k)
        hd.addWidget(self.f_disc, 1)
        hd.addWidget(self.f_prio, 1)
        self.f_disc.currentIndexChanged.connect(lambda *_: self.atualizar())
        self.f_prio.currentIndexChanged.connect(lambda *_: self.atualizar())
        self.nav_esq, self.nav_dir = esq, dir_
        self._nav_2l = None
        self._nav_layout(False)
        return self.nav_w

    def _nav_layout(self, segunda_linha):
        if segunda_linha == self._nav_2l:
            return
        self._nav_2l = segunda_linha
        while self.nav_g.count():
            self.nav_g.takeAt(0)
        if segunda_linha:  # janela estreita: filtros descem para uma segunda linha (nada é cortado)
            self.nav_g.addWidget(self.nav_esq, 0, 0)
            self.nav_g.addWidget(self.nav_dir, 1, 0)
            self.nav_g.setColumnStretch(0, 1)
            self.nav_g.setColumnStretch(1, 0)
        else:
            self.nav_g.addWidget(self.nav_esq, 0, 0)
            self.nav_g.addWidget(self.nav_dir, 0, 1)
            self.nav_g.setColumnStretch(0, 1)
            self.nav_g.setColumnStretch(1, 0)
            self.nav_dir.setMinimumWidth(470)

    def _planejamento(self):
        """Sete colunas que dividem a largura; rolagem horizontal só se nem a largura mínima de cada coluna couber."""
        self.plan = QScrollArea()
        self.plan.setWidgetResizable(True)
        self.plan.setMinimumHeight(250)
        self.plan.setFrameShape(QFrame.Shape.NoFrame)
        self.plan.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.plan.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.cols = QWidget()
        self.hl = QHBoxLayout(self.cols)
        self.hl.setContentsMargins(0, 0, 0, 0)
        self.hl.setSpacing(V.GAP_COLUNAS)
        self.plan.setWidget(self.cols)
        return self.plan

    def _cab_painel(self, icone, titulo, subtitulo, cor, ao_clicar, tipo):
        f = QFrame()
        f.setObjectName("painelSem")
        f.setProperty("tipo", tipo)
        _sem_compressao(f)
        v = QVBoxLayout(f)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)
        cab = QHBoxLayout()
        cab.setSpacing(10)
        cab.addWidget(_quadro(icone, cor, 34), 0, Qt.AlignmentFlag.AlignTop)
        tx = QVBoxLayout()
        tx.setSpacing(0)
        t = rotulo(titulo, "secao", tom_de(cor))
        s = rotulo(subtitulo, "apoio", "mut", elidir=True)
        tx.addWidget(t)
        tx.addWidget(s)
        cab.addLayout(tx, 1)
        ver = QPushButton("Ver todas →")
        ver.setObjectName("link")
        ver.setCursor(Qt.CursorShape.PointingHandCursor)
        ver.setProperty("tom", tom_de(cor))
        ver.clicked.connect(lambda _=False: ao_clicar())
        cab.addWidget(ver, 0, Qt.AlignmentFlag.AlignTop)
        v.addLayout(cab)
        corpo = QVBoxLayout()
        corpo.setSpacing(7)
        v.addLayout(corpo)
        mais = rotulo("", "apoio", "mut")
        v.addWidget(mais)
        v.addStretch(1)  # sobra de altura (painel ao lado mais alto) vai para o fim, não entre título e subtítulo
        return f, corpo, ver, mais

    def _paineis(self):
        pa = self._cab_painel("atencao", "Atividades que precisam de atenção", "Tarefas paradas há muito tempo no mesmo status.",
                              S["atencao"], lambda: self._alt("a"), "atencao")
        pz = self._cab_painel("prioridade", "Próximos prazos", "Próximas entregas, avaliações e compromissos.", S["prazos"],
                              lambda: self._alt("z"), "prazos")
        self.sec_a, self.la, self.ver_a, self.mais_a = pa
        self.sec_z, self.lz, self.ver_z, self.mais_z = pz
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(12)
        self._par_2c = None
        self._painel_layout(True)
        return self.grid

    def _painel_layout(self, lado):
        if lado == self._par_2c:
            return
        self._par_2c = lado
        while self.grid.count():
            self.grid.takeAt(0)
        if lado:  # 60% / 40%
            self.grid.addWidget(self.sec_a, 0, 0)
            self.grid.addWidget(self.sec_z, 0, 1)
            self.grid.setColumnStretch(0, 6)
            self.grid.setColumnStretch(1, 4)
        else:  # janela estreita: empilha
            self.grid.addWidget(self.sec_a, 0, 0)
            self.grid.addWidget(self.sec_z, 1, 0)
            self.grid.setColumnStretch(0, 1)
            self.grid.setColumnStretch(1, 0)

    def _secao_pendencias(self):
        """Pendências de semanas anteriores: seção recolhível e compacta (âmbar). Fechada ocupa uma linha."""
        f = QFrame()
        f.setObjectName("painelSem")
        f.setProperty("tipo", "anteriores")
        _sem_compressao(f)
        v = QVBoxLayout(f)
        v.setContentsMargins(14, 8, 14, 8)
        v.setSpacing(8)
        cab = QHBoxLayout()
        cab.setSpacing(10)
        cab.addWidget(_quadro("anteriores", S["anterior"], 28))
        cab.addWidget(rotulo("Pendências de semanas anteriores", "secao", "ambar"))
        self.pend_num = rotulo("", "corpo", "ambar", "forte")
        self.pend_qtd = rotulo("", "corpo", "mut")
        cab.addWidget(self.pend_num)
        cab.addWidget(self.pend_qtd)
        cab.addStretch()
        self.ver_p = QPushButton("Expandir")
        self.ver_p.setObjectName("link")
        self.ver_p.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ver_p.setProperty("tom", "ambar")
        self.ver_p.clicked.connect(lambda _=False: self._alt("p"))
        cab.addWidget(self.ver_p)
        v.addLayout(cab)
        self.pend_corpo = QWidget()
        self.pend_corpo.setProperty("sup", "transparente")
        vc = QVBoxLayout(self.pend_corpo)
        vc.setContentsMargins(0, 0, 0, 0)
        vc.setSpacing(7)
        self.ord = QComboBox()
        self.ord.addItem("Ordenar por prioridade", "prioridade")
        self.ord.addItem("Ordenar por maior atraso", "atraso")
        self.ord.currentIndexChanged.connect(lambda *_: self.atualizar())
        self.lpd = QVBoxLayout()
        self.lpd.setSpacing(7)
        vc.addWidget(self.ord, 0, Qt.AlignmentFlag.AlignLeft)
        vc.addLayout(self.lpd)
        v.addWidget(self.pend_corpo)
        return f

    # ================= responsividade =================
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._adaptar()

    def _adaptar(self):
        """Reorganiza (não só comprime) conforme o tamanho REAL da área de conteúdo."""
        w, h = max(self.width(), 1), max(self.height(), 1)
        est = (V.camada(w), V.abreviar_dias(w), V.itens_visiveis(h))
        mh, mv, sp = V.margens(w)
        self.v.setContentsMargins(mh, mv, mh, mv - 2)
        self.v.setSpacing(sp)
        self._nav_layout(V.filtros_em_segunda_linha(w))
        self._painel_layout(V.paineis_lado_a_lado(w))
        self.sub.setVisible(w >= 760)
        self.ind_txt.setVisible(w >= 860)  # janela estreita: o indicador fica só com o gráfico (o texto vai para o tooltip)
        if self._pronto and est != self._est:  # mudou algo que altera o CONTEÚDO (nomes dos dias, nº de itens)
            self._est = est
            self.atualizar()
        self._est = est
