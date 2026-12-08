"""Construção dos layouts da tela (cadastros): cabeçalho, barras, painéis e a adaptação ao tamanho da janela.
Mixin usado por PaginaCadastros; os métodos aqui só montam widgets e não leem o banco."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLineEdit, QMenu, QProgressBar, QPushButton, QScrollArea,
                               QStackedWidget, QToolButton, QVBoxLayout, QWidget)
from organizador.ui.componentes.base import CabecalhoTela, CartaoCor
from organizador.ui.componentes.icones import com_icone, qicone
from organizador.ui.tema import disciplinas_visual as V
from organizador.ui.tema.semana_visual import S
from organizador.ui.paginas.cadastros_componentes import _quadro, _pilula, _texto, _soltar, _botao


class MontagemCadastros:
    # ================= construção =================
    def _cabecalho(self):
        w = CabecalhoTela("disciplinas", "Disciplinas / Categorias", "Gerencie suas disciplinas, informações e categorias de tarefas.")
        self.sub = w.sub
        return w

    def _painel(self, nome="painel"):
        f = QFrame()
        f.setObjectName(nome)
        f.setProperty("sup", "painelG")
        return f

    def _painel_lista(self):
        f = self._painel("painelLista")
        f.setMinimumWidth(V.LISTA_MIN)
        v = QVBoxLayout(f)
        v.setContentsMargins(14, 14, 14, 12)
        v.setSpacing(10)
        topo = QHBoxLayout()
        topo.setSpacing(8)
        self.lbl_titulo = _texto("Disciplinas (0)", 17, S["tx"], True, False)
        self.b_recolher = QToolButton()
        com_icone(self.b_recolher, "expandir", S["tx2"])
        self.b_recolher.setToolTip("Mostrar/ocultar a lista de disciplinas")
        self.b_recolher.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_recolher.clicked.connect(lambda _=False: self._alternar_lista())
        self.b_recolher.setVisible(False)
        self.b_nova = _botao("Nova disciplina", True, 36, "novo")
        self.b_nova.clicked.connect(lambda _=False: self._nova_disciplina())
        topo.addWidget(self.b_recolher)
        topo.addWidget(self.lbl_titulo, 1)
        topo.addWidget(self.b_nova)
        v.addLayout(topo)
        self.lbl_sel_compacta = _texto("", 13, S["tx2"], False, False)
        self.lbl_sel_compacta.setVisible(False)
        v.addWidget(self.lbl_sel_compacta)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar disciplina...")
        self.busca.addAction(qicone("buscar", S["tx2"]), QLineEdit.ActionPosition.LeadingPosition)
        self.busca.setClearButtonEnabled(True)
        self.busca.setMinimumHeight(36)
        self.busca.textChanged.connect(lambda *_: self._mudou_filtro())
        v.addWidget(self.busca)
        self.filtros_w = QWidget()
        hf = QHBoxLayout(self.filtros_w)
        hf.setContentsMargins(0, 0, 0, 0)
        hf.setSpacing(6)
        self.b_estado = {}
        for k, rot in V.ESTADOS:
            b = QPushButton(rot)
            b.setCheckable(True)
            b.setProperty("variante", "chip")
            b.setMinimumHeight(32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=k: self._set_estado(k))
            self.b_estado[k] = b
            hf.addWidget(b)
        hf.addStretch()
        v.addWidget(self.filtros_w)
        self.rol_lista = QScrollArea()
        self.rol_lista.setWidgetResizable(True)
        self.rol_lista.setFrameShape(QFrame.Shape.NoFrame)
        self.rol_lista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        corpo = QWidget()
        self.lista = QVBoxLayout(corpo)
        self.lista.setContentsMargins(0, 0, 6, 0)
        self.lista.setSpacing(8)
        self.rol_lista.setWidget(corpo)
        v.addWidget(self.rol_lista, 1)
        return f

    def _painel_detalhe(self):
        self.pilha_det = QStackedWidget()
        # --- página 0: sem seleção / sem disciplinas
        ph = self._painel("painelVazio")
        vp = QVBoxLayout(ph)
        vp.setContentsMargins(24, 24, 24, 24)
        vp.addStretch()
        self.ph_icone = _quadro("disciplinas", S["tx3"], 56)
        vp.addWidget(self.ph_icone, 0, Qt.AlignmentFlag.AlignHCenter)
        self.ph_texto = _texto(V.VAZIO["selecione"], 15, S["tx2"])
        self.ph_texto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vp.addWidget(self.ph_texto)
        self.b_primeira = _botao("Cadastrar primeira disciplina", True, 38, "novo")
        self.b_primeira.clicked.connect(lambda _=False: self._nova_disciplina())
        vp.addWidget(self.b_primeira, 0, Qt.AlignmentFlag.AlignHCenter)
        vp.addStretch()
        self.pilha_det.addWidget(ph)
        # --- página 1: detalhe com rolagem vertical própria
        self.rol_det = QScrollArea()
        self.rol_det.setWidgetResizable(True)
        self.rol_det.setFrameShape(QFrame.Shape.NoFrame)
        self.rol_det.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        c = QWidget()
        self.det = QVBoxLayout(c)
        self.det.setContentsMargins(0, 0, 6, 0)
        self.det.setSpacing(12)
        for bloco in (self._bloco_ident(), self._bloco_info(), self._bloco_descricao(), self._bloco_progresso(),
                      self._bloco_categorias(), self._bloco_acoes()):
            self.det.addWidget(bloco)
        self.det.addStretch()
        self.rol_det.setWidget(c)
        self.pilha_det.addWidget(self.rol_det)
        return self.pilha_det

    # ---- blocos do detalhe
    def _bloco_ident(self):
        self.f_ident = CartaoCor(fundo=S["painel"], borda=S["borda"], larg_barra=5, raio=16)
        self.gi = QGridLayout(self.f_ident)
        self.gi.setContentsMargins(18, 16, 16, 16)
        self.gi.setHorizontalSpacing(12)
        self.gi.setVerticalSpacing(10)
        self.ident_icone = QWidget()
        self.ident_icone_l = QHBoxLayout(self.ident_icone)
        self.ident_icone_l.setContentsMargins(0, 0, 0, 0)
        self.ident_txt = QWidget()
        col = QVBoxLayout(self.ident_txt)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        self.lbl_nome = _texto("", 24, S["tx"], True)
        self.lbl_codigo = _texto("", 13, S["tx2"])
        self.tag_arq = _pilula("Arquivada", S["anterior"], 22)
        col.addWidget(self.lbl_nome)
        linha = QHBoxLayout()
        linha.setSpacing(8)
        linha.addWidget(self.lbl_codigo)
        linha.addWidget(self.tag_arq)
        linha.addStretch()
        col.addLayout(linha)
        self.ident_btns = QWidget()
        hb = QHBoxLayout(self.ident_btns)
        hb.setContentsMargins(0, 0, 0, 0)
        hb.setSpacing(8)
        self.b_editar = _botao("Editar", icone="editar")
        self.b_editar.clicked.connect(lambda _=False: self._editar())
        self.b_arq = _botao("Arquivar", icone="arquivar")
        self.b_arq.clicked.connect(lambda _=False: self._alternar_arquivo())
        self.b_menu = QToolButton()
        com_icone(self.b_menu, "mais", S["tx"], 18)
        self.b_menu.setToolTip("Mais ações")
        self.b_menu.setMinimumSize(36, 36)
        self.b_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.b_menu.setProperty("variante", "secundario")
        self.b_menu.setAccessibleName("Mais ações da disciplina")
        self.menu = QMenu(self.b_menu)
        self.b_menu.setMenu(self.menu)
        for b in (self.b_editar, self.b_arq, self.b_menu):
            hb.addWidget(b)
        self._ident_layout(True)
        return self.f_ident

    def _ident_layout(self, linha):
        if linha == self._ident_linha:
            return
        self._ident_linha = linha
        _soltar(self.gi)
        self.gi.addWidget(self.ident_icone, 0, 0)
        self.gi.addWidget(self.ident_txt, 0, 1)
        if linha:
            self.gi.addWidget(self.ident_btns, 0, 2)
            self.gi.setColumnStretch(1, 1)
        else:
            self.gi.addWidget(self.ident_btns, 1, 0, 1, 2)
            self.gi.setColumnStretch(1, 1)

    def _bloco_info(self):
        self.f_info = QWidget()
        self.gin = QGridLayout(self.f_info)
        self.gin.setContentsMargins(0, 0, 0, 0)
        self.gin.setSpacing(10)
        self.info = {}
        for k, rot, simb in (("professor", "Professor", "professor"), ("semestre", "Semestre", "semestre"), ("cor", "Cor", "nao_selecionado")):
            f = QFrame()
            f.setProperty("sup", "painel")
            h = QHBoxLayout(f)
            h.setContentsMargins(14, 12, 14, 12)
            h.setSpacing(10)
            q = _quadro(simb, S["acao"], 34)
            h.addWidget(q, 0, Qt.AlignmentFlag.AlignVCenter)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(_texto(rot, 12, S["tx2"]))
            val = _texto("", 15, S["tx"], True)
            col.addWidget(val)
            h.addLayout(col, 1)
            self.info[k] = (f, val, q)
        self._info_posicionar(3)
        return self.f_info

    def _info_posicionar(self, cols):
        self._info_cols = cols
        _soltar(self.gin)
        for i, (r, c) in enumerate(V.grade(3, cols)):
            self.gin.addWidget(self.info[("professor", "semestre", "cor")[i]][0], r, c)
        for c in range(3):
            self.gin.setColumnStretch(c, 1 if c < cols else 0)

    def _bloco_descricao(self):
        self.f_desc = self._painel("descricao")
        v = QVBoxLayout(self.f_desc)
        v.setContentsMargins(18, 14, 18, 14)
        v.setSpacing(6)
        v.addWidget(_texto("Descrição", 16, S["tx"], True, False))
        self.lbl_desc = _texto("", 13, S["tx2"])
        self.lbl_desc.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.lbl_desc)
        return self.f_desc

    def _bloco_progresso(self):
        f = self._painel("progresso")
        v = QVBoxLayout(f)
        v.setContentsMargins(18, 14, 18, 16)
        v.setSpacing(10)
        topo = QHBoxLayout()
        topo.addWidget(_texto("Progresso das tarefas", 16, S["tx"], True, False), 1)
        self.lbl_pct = _texto("—", 18, S["ok"], True, False)
        topo.addWidget(self.lbl_pct)
        v.addLayout(topo)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setTextVisible(False)
        self.barra.setFixedHeight(10)
        v.addWidget(self.barra)
        self.f_cont = QWidget()
        hc = QHBoxLayout(self.f_cont)
        hc.setContentsMargins(0, 0, 0, 0)
        hc.setSpacing(18)
        self.cont = {}
        for k, rot, cor in (("concluidas", "Concluídas", S["ok"]), ("pendentes", "Pendentes", S["acao"]), ("atrasadas", "Atrasadas", S["atencao"])):
            l = _texto("", 13, cor, True, False)
            self.cont[k] = (l, rot)
            hc.addWidget(l)
        hc.addStretch()
        v.addWidget(self.f_cont)
        self.f_sem_tarefas = QWidget()
        hs = QHBoxLayout(self.f_sem_tarefas)
        hs.setContentsMargins(0, 0, 0, 0)
        hs.addWidget(_texto(V.VAZIO["sem_tarefas"], 13, S["tx2"]), 1)
        self.b_add_vazio = _botao("+  Adicionar tarefa", True)
        self.b_add_vazio.clicked.connect(lambda _=False: self._nova_tarefa())
        hs.addWidget(self.b_add_vazio)
        v.addWidget(self.f_sem_tarefas)
        return f

    def _bloco_categorias(self):
        f = self._painel("categorias")
        v = QVBoxLayout(f)
        v.setContentsMargins(18, 14, 18, 16)
        v.setSpacing(10)
        self.f_cat_cab = QWidget()
        self.gcab = QGridLayout(self.f_cat_cab)
        self.gcab.setContentsMargins(0, 0, 0, 0)
        self.gcab.setHorizontalSpacing(8)
        self.gcab.setVerticalSpacing(6)
        self.cat_tit = _texto("Categorias relacionadas", 16, S["tx"], True, False)
        self.b_cat_nova = _botao("Nova categoria", False, 32, "novo")
        self.b_cat_nova.clicked.connect(lambda _=False: self._nova_categoria())
        self.b_cat_ger = _botao("Gerenciar categorias", False, 32)
        self.b_cat_ger.setProperty("variante", "linkSutil")
        self.b_cat_ger.clicked.connect(lambda _=False: self._gerenciar())
        self._cat_cab_layout(True)
        v.addWidget(self.f_cat_cab)
        self.f_cat_grade = QWidget()
        self.gcat = QGridLayout(self.f_cat_grade)
        self.gcat.setContentsMargins(0, 0, 0, 0)
        self.gcat.setSpacing(10)
        v.addWidget(self.f_cat_grade)
        self.f_cat_vazio = QWidget()
        hv = QHBoxLayout(self.f_cat_vazio)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.addWidget(_texto(V.VAZIO["sem_categorias"], 13, S["tx2"]), 1)
        self.b_cat_ger2 = _botao("Gerenciar categorias", False, 34)
        self.b_cat_ger2.clicked.connect(lambda _=False: self._gerenciar())
        hv.addWidget(self.b_cat_ger2)
        v.addWidget(self.f_cat_vazio)
        return f

    def _cat_cab_layout(self, linha):
        if linha == self._cat_cab_linha:
            return
        self._cat_cab_linha = linha
        _soltar(self.gcab)
        if linha:
            self.gcab.addWidget(self.cat_tit, 0, 0)
            self.gcab.addWidget(self.b_cat_nova, 0, 1)
            self.gcab.addWidget(self.b_cat_ger, 0, 2)
            self.gcab.setColumnStretch(0, 1)
        else:
            self.gcab.addWidget(self.cat_tit, 0, 0, 1, 2)
            self.gcab.addWidget(self.b_cat_nova, 1, 0)
            self.gcab.addWidget(self.b_cat_ger, 1, 1)
            self.gcab.setColumnStretch(0, 0)

    def _bloco_acoes(self):
        f = self._painel("acoes")
        v = QVBoxLayout(f)
        v.setContentsMargins(18, 14, 18, 16)
        v.setSpacing(10)
        v.addWidget(_texto("Ações da disciplina", 16, S["tx"], True, False))
        self.f_acoes = QWidget()
        self.ga = QGridLayout(self.f_acoes)
        self.ga.setContentsMargins(0, 0, 0, 0)
        self.ga.setSpacing(8)
        self.b_add_tarefa = _botao("Adicionar tarefa", False, 38, "novo")  # a ação principal da tela é "Nova disciplina"
        self.b_add_tarefa.clicked.connect(lambda _=False: self._nova_tarefa())
        self.b_add_cat = _botao("Adicionar categoria", False, 38, "categoria")
        self.b_add_cat.clicked.connect(lambda _=False: self._nova_categoria())
        self.b_ver_tarefas = _botao("Ver tarefas", False, 38, "tarefas")
        self.b_ver_tarefas.clicked.connect(lambda _=False: self._ver_tarefas())
        # Não há botão de estatísticas: a aba ainda não existe. A base de dados já está pronta (CadastroServico.base_estatisticas).
        self._acoes_posicionar(True)
        v.addWidget(self.f_acoes)
        return f

    def _acoes_posicionar(self, linha):
        if linha == self._acoes_linha:
            return
        self._acoes_linha = linha
        _soltar(self.ga)
        for i, b in enumerate((self.b_add_tarefa, self.b_add_cat, self.b_ver_tarefas)):
            r, c = (0, i) if linha else (i // 2, i % 2)
            self.ga.addWidget(b, r, c)
        for c in range(3):
            self.ga.setColumnStretch(c, 1 if (linha or c < 2) else 0)

    # ================= responsividade =================
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._adaptar()

    def _adaptar(self):
        w = max(self.width(), 1)
        mh, mv, sp = V.margens(w)
        self.v.setContentsMargins(mh, mv, mh, mv - 4)
        self.v.setSpacing(sp + 2)
        self.sub.setVisible(w >= 700)
        cam = V.camada(w)
        lado = V.painel_lista_lado_a_lado(w)
        self._layout_corpo(lado)
        self.b_recolher.setVisible(not lado)
        if lado and not self.lista_aberta:
            self.lista_aberta = True  # ao voltar ao layout largo a lista sempre reaparece
        self._aplicar_lista_aberta()
        if not lado:
            self.painel_lista.setMaximumHeight(16777215 if not self.lista_aberta else V.altura_lista_compacta(self.height()) + 150)
        else:
            self.painel_lista.setMaximumHeight(16777215)
        _, wd = V.larguras(w)
        self._ajustar_detalhe(wd)
        self._camada = cam

    def _ajustar_detalhe(self, wd):
        self._wd = wd
        if V.colunas_info(wd) != self._info_cols:
            self._info_posicionar(V.colunas_info(wd))
        self._ident_layout(wd >= 520)
        self._cat_cab_layout(wd >= 520)
        self._acoes_posicionar(V.acoes_em_linha(wd))
        if self._pronto and V.colunas_categorias(wd) != self._cat_cols:
            self._render_categorias()

    def _layout_corpo(self, lado):
        if lado == self._lado:
            return
        self._lado = lado
        _soltar(self.gc)
        if lado:
            self.gc.addWidget(self.painel_lista, 0, 0)
            self.gc.addWidget(self.painel_det, 0, 1)
            self.gc.setColumnStretch(0, 35)
            self.gc.setColumnStretch(1, 65)
            self.gc.setRowStretch(0, 1)
            self.gc.setRowStretch(1, 0)
        else:
            self.gc.addWidget(self.painel_lista, 0, 0)
            self.gc.addWidget(self.painel_det, 1, 0)
            self.gc.setColumnStretch(0, 1)
            self.gc.setColumnStretch(1, 0)
            self.gc.setRowStretch(0, 0)
            self.gc.setRowStretch(1, 1)
