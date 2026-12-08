from datetime import date

from PySide6.QtCore import QPoint, QRect, QTimer, Qt, Slot
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from organizador.servicos.calendario_servico import TIPO_TAREFA, deslocar_mes
from organizador.ui.componentes.calendario_widgets import CelulaDia, FiltroCat, FlowLayout, ItemLegenda, SeletorMes
from organizador.ui.componentes.base import CabecalhoTela, CartaoCor, rotulo
from organizador.ui.componentes.dialogo_evento import DialogoEvento
from organizador.ui.componentes.icones import com_icone
from organizador.ui.componentes.dialogo_tarefa import DialogoTarefa
from organizador.ui.paginas.inicio import MESES
from organizador.ui.paginas.semana_componentes import CURTO, DIAS, NOME_PRIO, NOME_STATUS, limpar, pl
from organizador.ui.tema import calendario_visual as V
from organizador.ui.tema.paleta import P
from organizador.utilitarios.datas import fmt

K = V.CAL
LARGURA_NOMES_CURTOS = 1180  # abaixo disso os filtros usam nomes abreviados (o nome completo fica no tooltip)

# os estilos do Calendário estão na folha única (tema/estilo.py, bloco CALENDARIO), por objectName


class PopoverDia(QDialog):
    """Resumo flutuante do dia, aberto junto à célula clicada. Fecha ao clicar fora, com Esc ou no "x". Usa os dados reais
    do CalendarioServico, com os mesmos filtros da grade. Ações que abrem outras janelas fecham o popover, executam e
    o reabrem com o dia atualizado (um popover não pode ficar aberto sob um diálogo modal)."""

    LARGURA = 340

    def __init__(self, pag, data):
        super().__init__(pag)
        self.setObjectName("popover_dia")
        self.setWindowFlags(Qt.WindowType.Popup)
        self.pag, self.data = pag, data
        self.setFixedWidth(self.LARGURA)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 14)
        v.setSpacing(8)
        cab = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        self.tit = rotulo("", "secao", quebra=True)
        self.sub = rotulo("", "apoio", "mut")
        col.addWidget(self.tit)
        col.addWidget(self.sub)
        fechar = com_icone(QPushButton(), "fechar", K["texto2"])
        fechar.setObjectName("cal_link")
        fechar.setToolTip("Fechar (Esc)")
        fechar.setCursor(Qt.CursorShape.PointingHandCursor)
        fechar.clicked.connect(lambda _=False: self.reject())
        cab.addLayout(col, 1)
        cab.addWidget(fechar, 0, Qt.AlignmentFlag.AlignTop)
        v.addLayout(cab)
        self.vazio = rotulo("Nenhuma tarefa ou evento nesta data.", "corpo", "mut", quebra=True)
        self.vazio.setContentsMargins(0, 10, 0, 10)
        v.addWidget(self.vazio)
        self.rol = QScrollArea()  # só rola se houver muitos itens; o popover tem altura máxima
        self.rol.setWidgetResizable(True)
        self.rol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rol.setFrameShape(QFrame.Shape.NoFrame)
        self.corpo = QWidget()
        self.lv = QVBoxLayout(self.corpo)
        self.lv.setContentsMargins(0, 0, 4, 0)
        self.lv.setSpacing(6)
        self.rol.setWidget(self.corpo)
        v.addWidget(self.rol)
        novo = com_icone(QPushButton("Novo evento neste dia"), "novo", P["sobre_acao"])
        novo.setObjectName("cal_primario")
        novo.clicked.connect(lambda _=False: self._acao(lambda: pag._novo(data)))
        v.addWidget(novo)
        self.recarregar()

    def recarregar(self):
        p = self.pag
        itens = p.ctx.calendario.dia(self.data, p._tipos(), p.f_disc.currentData(), p._termo())
        dt = date.fromisoformat(self.data)
        nt = sum(i["origem"] == "tarefa" for i in itens)
        self.tit.setText(f"{DIAS[dt.weekday()]}, {dt.day:02d} de {MESES[dt.month - 1]} de {dt.year}")
        self.sub.setText(f"{pl(len(itens), 'compromisso', 'compromissos')}  ·  {pl(nt, 'tarefa', 'tarefas')}  ·  "
                         f"{pl(len(itens) - nt, 'evento', 'eventos')}" if itens else "")
        limpar(self.lv)
        for it in itens:
            self.lv.addWidget(self._linha(it))
        self.lv.addStretch()
        self.vazio.setVisible(not itens)
        self.rol.setVisible(bool(itens))
        n = min(len(itens), 4)
        self.rol.setMinimumHeight(0 if not itens else 78 * n + 6 * max(n - 1, 0) + 4)
        self.rol.setMaximumHeight(16777215 if not itens else 78 * 4 + 6 * 3 + 4)

    def _linha(self, it):
        cor, fundo, _ = V.estilo(it["tipo"], it.get("cor"))
        f = CartaoCor(fundo=fundo, borda=V.mistura(fundo, cor, 0.25), barra=cor, larg_barra=3, raio=8)
        v = QVBoxLayout(f)
        v.setContentsMargins(10, 6, 8, 6)
        v.setSpacing(1)
        t = rotulo(it["titulo"], "corpo", "mut" if it["concluido"] else None, "medio", quebra=True, riscado=it["concluido"])
        hora = (it["hora"] + (f"–{it['hora_fim']}" if it["hora_fim"] else "")) if it["hora"] else None
        meta = [hora, it["tipo_nome"], it["disciplina_nome"]]
        if it["origem"] == "tarefa":
            meta += [f"prioridade {NOME_PRIO[it['prioridade']].lower()}", NOME_STATUS[it["status"]].lower()]
        m = rotulo("  ·  ".join(x for x in meta if x), "apoio", "mut", quebra=True)
        acoes = QHBoxLayout()
        acoes.setSpacing(4)
        botoes = [("Detalhes", lambda: self.pag.detalhes(it))]
        if it["origem"] == "evento":
            botoes.append(("Editar", lambda: self.pag._editar_evento(it["id"])))
        else:
            botoes.append(("Abrir tarefa", lambda: self.pag._editar_tarefa(it["id"])))
            botoes.append(("Categoria", lambda: self.pag._menu_tipo(it, QCursor.pos())))
            if self.pag.abrir_semana:
                botoes.append(("Minha Semana", lambda: self.pag._ir_semana(it["data"])))
        for txt, fn in botoes:
            b = QPushButton(txt)
            b.setObjectName("cal_link")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, g=fn: self._acao(g))
            acoes.addWidget(b)
        acoes.addStretch()
        for w in (t, m):
            v.addWidget(w)
        v.addLayout(acoes)
        return f

    def _acao(self, fn):
        pag, data = self.pag, self.data
        self.accept()
        QTimer.singleShot(0, lambda: pag._acao_dia(fn, data))


class PaginaCalendario(QWidget):
    """Calendário mensal como elemento principal. Toda a lógica está em CalendarioServico; tarefas só são
    alteradas pelo serviço de tarefas. A grade ocupa a largura disponível (sete colunas iguais, sem rolagem horizontal)."""

    def __init__(self, ctx, abrir_semana=None):
        super().__init__()
        self.setObjectName("cal_pag")
        self.ctx, self.abrir_semana, self._navegou, self._popover, self._ancora = ctx, abrir_semana, False, None, None
        hoje = ctx.calendario.hoje()
        self.ano, self.mes, self.sel = hoje.year, hoje.month, hoje.isoformat()
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        rol = QScrollArea()  # só rola na vertical, e apenas se a janela for baixa demais para a grade
        rol.setWidgetResizable(True)
        rol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        cont = QWidget()
        cont.setObjectName("cal_cont")
        rol.setWidget(cont)
        raiz.addWidget(rol)
        v = QVBoxLayout(cont)
        v.setContentsMargins(22, 18, 22, 18)
        v.setSpacing(14)

        # 1) cabeçalho
        v.addWidget(CabecalhoTela("calendario", "Calendário", "Visualize e gerencie seus compromissos, prazos e tarefas."))

        # 2) navegação e ações
        nav = QHBoxLayout()
        nav.setSpacing(8)
        for ic, dica, delta in (("voltar", "Mês anterior", -1), ("avancar", "Próximo mês", 1)):
            b = com_icone(QPushButton(), ic, K["texto"])
            b.setObjectName("cal_btn")
            b.setToolTip(dica)
            b.setFixedWidth(40)
            b.clicked.connect(lambda _=False, dl=delta: self._mover(dl))
            nav.addWidget(b)
        self.titulo_mes = QLabel()
        self.titulo_mes.setObjectName("cal_mes")
        nav.addSpacing(6)
        nav.addWidget(self.titulo_mes)
        self.b_mes = com_icone(QPushButton(), "expandir", K["texto"])
        self.b_mes.setObjectName("cal_btn")
        self.b_mes.setToolTip("Ir para outro mês ou ano")
        self.b_mes.setFixedWidth(40)
        self.b_mes.clicked.connect(lambda _=False: self._seletor())
        hj = QPushButton("Hoje")
        hj.setObjectName("cal_btn")
        hj.clicked.connect(lambda _=False: self._hoje())
        nav.addWidget(self.b_mes)
        nav.addWidget(hj)
        nav.addStretch(1)
        self.busca = QLineEdit(placeholderText="Pesquisar no calendário...")
        self.busca.setObjectName("cal_busca")
        self.busca.setClearButtonEnabled(True)
        self.busca.setMinimumWidth(120)
        self.busca.setMaximumWidth(260)
        self.busca.setVisible(False)
        self.busca.textChanged.connect(lambda _=None: self.atualizar())
        self.b_busca = com_icone(QPushButton(), "buscar", K["texto"])
        self.b_busca.setObjectName("cal_btn")
        self.b_busca.setCheckable(True)
        self.b_busca.setToolTip("Pesquisar compromissos pelo nome, local ou disciplina")
        self.b_busca.setFixedWidth(40)
        self.b_busca.toggled.connect(self._alterna_busca)
        novo = com_icone(QPushButton("Novo evento"), "novo", P["sobre_acao"])
        novo.setShortcut("Ctrl+N")
        novo.setToolTip("Novo evento (Ctrl+N)")
        novo.setObjectName("cal_primario")
        novo.clicked.connect(lambda _=False: self._novo(self.sel))
        nav.addWidget(self.busca)
        nav.addWidget(self.b_busca)
        nav.addWidget(novo)
        v.addLayout(nav)

        # 3) filtros (quebram de linha; o seletor de disciplina entra no mesmo fluxo)
        self.fw = QWidget()
        self.fw.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        fl = FlowLayout(self.fw, 8, 8)
        self.chk = {}
        cats = [(TIPO_TAREFA, "Tarefas", None)] + [(c["chave"], c["nome"], c["cor"]) for c in ctx.calendario.categorias()]
        for chave, nome, cor in cats:
            f = FiltroCat(chave, nome, V.nome_curto(chave, nome), cor)
            f.toggled.connect(lambda _=False: self.atualizar())
            self.chk[chave] = f
            fl.addWidget(f)
        self.f_disc = QComboBox()
        self.f_disc.setObjectName("cal_combo")
        self.f_disc.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.f_disc.setMinimumContentsLength(18)
        self.f_disc.currentIndexChanged.connect(lambda _=0: self.atualizar())
        fl.addWidget(self.f_disc)
        v.addWidget(self.fw)

        # 4) grade mensal (cabeçalho dos dias na linha 0 da própria grade: alinhado com as colunas)
        self.gridw = QWidget()
        self.gridw.setObjectName("cal_cont")
        self.gridw.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.gl = QGridLayout(self.gridw)
        self.gl.setContentsMargins(0, 0, 0, 0)
        self.gl.setSpacing(6)
        v.addWidget(self.gridw, 1)

        # 5) legenda (recolhível)
        self.leg = QFrame()
        self.leg.setObjectName("cal_leg")
        lh = QHBoxLayout(self.leg)
        lh.setContentsMargins(14, 8, 8, 8)
        self.leg_itens = QWidget()
        ll = FlowLayout(self.leg_itens, 16, 6)
        for chave, nome, cor in cats:
            ll.addWidget(ItemLegenda(chave, nome, cor))
        self.leg_itens.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        self.b_leg = QPushButton("Legenda")
        self.b_leg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)  # seta depois do texto
        com_icone(self.b_leg, "recolher", K["texto2"], 14)
        self.b_leg.setObjectName("cal_link")
        self.b_leg.setToolTip("Recolher ou mostrar a legenda")
        self.b_leg.clicked.connect(lambda _=False: self._alterna_legenda())
        lh.addWidget(self.leg_itens, 1)
        lh.addWidget(self.b_leg, 0, Qt.AlignmentFlag.AlignTop)
        v.addWidget(self.leg)

    # ---------- filtros / navegação ----------
    def _tipos(self):
        marcados = {k for k, cb in self.chk.items() if cb.isChecked()}
        return None if len(marcados) == len(self.chk) else marcados

    def _termo(self):
        return self.busca.text().strip() or None

    @Slot(bool)

    def _alterna_busca(self, ligado):
        self.busca.setVisible(ligado)
        if ligado:
            self.busca.setFocus()
        elif self.busca.text():
            self.busca.clear()  # o clear dispara textChanged -> atualizar()

    def _alterna_legenda(self):
        aberta = not self.leg_itens.isVisible()
        self.leg_itens.setVisible(aberta)
        com_icone(self.b_leg, "recolher" if aberta else "expandir", K["texto2"], 14)

    def _mover(self, delta):
        self.ano, self.mes = deslocar_mes(self.ano, self.mes, delta)
        self.sel = date(self.ano, self.mes, 1).isoformat()
        self.atualizar()

    def _hoje(self):
        h = self.ctx.calendario.hoje()
        self.ano, self.mes, self.sel = h.year, h.month, h.isoformat()
        self.atualizar()

    def ir_para(self, data):
        d = date.fromisoformat(data)
        self.ano, self.mes, self.sel = d.year, d.month, data
        self.atualizar()

    def _seletor(self):
        s = SeletorMes(self.ano, self.mes, MESES, self)
        s.escolhido.connect(self._vai_para_mes)
        s.adjustSize()
        s.move(self.b_mes.mapToGlobal(QPoint(0, self.b_mes.height() + 4)))
        s.show()
        self._seletor_aberto = s

    @Slot(int, int)

    def _vai_para_mes(self, ano, mes):
        self.ano, self.mes, self.sel = ano, mes, date(ano, mes, 1).isoformat()
        self.atualizar()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        curto = self.width() < LARGURA_NOMES_CURTOS
        for f in self.chk.values():
            f.definir_curto(curto)

    # ---------- grade ----------
    def atualizar(self):
        cal, tipos = self.ctx.calendario, self._tipos()
        atual = self.f_disc.currentData()
        self.f_disc.blockSignals(True)
        self.f_disc.clear()
        self.f_disc.addItem("Todas as disciplinas", None)
        for d in self.ctx.disciplinas.listar():
            self.f_disc.addItem(d["nome"] + ("  (arquivada)" if d["arquivada"] else ""), d["id"])  # histórico continua filtrável
        self.f_disc.setCurrentIndex(max(self.f_disc.findData(atual), 0))
        self.f_disc.blockSignals(False)
        self.titulo_mes.setText(f"{MESES[self.mes - 1].capitalize()} de {self.ano}")
        limpar(self.gl)
        semanas = cal.mes(self.ano, self.mes, tipos, self.f_disc.currentData(), self._termo())["semanas"]
        for r in range(8):
            self.gl.setRowStretch(r, 0)
        for c in range(7):
            self.gl.setColumnStretch(c, 1)
            self.gl.setColumnMinimumWidth(c, 0)
        for i, nome in enumerate(CURTO):
            h = QLabel(nome)
            h.setAlignment(Qt.AlignmentFlag.AlignCenter)
            h.setObjectName("cal_semana")
            h.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.gl.addWidget(h, 0, i)
        for r, semana in enumerate(semanas, 1):
            self.gl.setRowStretch(r, 1)  # só as linhas usadas dividem a altura (4, 5 ou 6 semanas)
            for c, d in enumerate(semana):
                cel = CelulaDia(d, {}, d["data"] == self.sel)
                cel.clicado.connect(self._clicou)
                cel.menu.connect(self._ctx_etiqueta)
                self.gl.addWidget(cel, r, c)
        self.gridw.setMinimumHeight(30 + len(semanas) * 72)  # abaixo disso a PÁGINA rola na vertical

    # ---------- categoria (tipo) de tarefas ----------
    @Slot(object, object)
    def _ctx_etiqueta(self, it, pos):
        if it["origem"] == "tarefa":  # eventos já têm categoria própria, editada no formulário do evento
            self._menu_tipo(it, pos)

    def _menu_tipo(self, it, pos):
        """'Alterar categoria': muda só o campo `tipo` do registro ORIGINAL da tarefa (reversível; sem criar evento)."""
        atual = self.ctx.tarefas.r.obter(it["id"])
        if not atual:
            return
        m = QMenu(self)
        m.addAction(f"Alterar categoria de “{it['titulo'][:40]}”").setEnabled(False)
        m.addSeparator()
        for chave, nome in [("tarefa", "Tarefas")] + [(c["chave"], c["nome"]) for c in self.ctx.calendario.categorias()]:
            a = m.addAction(nome)
            a.setCheckable(True)
            a.setChecked(chave == atual["tipo"])
            a.triggered.connect(lambda _=False, k=chave: self._tenta(self.ctx.tarefas.alterar_tipo, it["id"], k))
        m.exec(pos)

    # ---------- popover do dia ----------
    @Slot(object)
    def _clicou(self, celula):
        self._ancora = QRect(celula.mapToGlobal(QPoint(0, 0)), celula.size())  # a célula é recriada ao atualizar
        self.sel = celula.d["data"]
        self.atualizar()
        self._abrir_dia(self.sel)

    def _abrir_dia(self, data):
        p = PopoverDia(self, data)
        p.adjustSize()
        a, w, h = self._ancora, p.width(), p.height()
        tela = self.screen().availableGeometry()
        x = a.right() + 8
        if x + w > tela.right():  # sem espaço à direita: abre à esquerda da célula
            x = a.left() - w - 8
        x = max(tela.left() + 4, min(x, tela.right() - w - 4))
        y = max(tela.top() + 4, min(a.top(), tela.bottom() - h - 4))
        p.move(x, y)
        p.show()
        self._popover = p

    def _acao_dia(self, fn, data):
        """Executa uma ação iniciada no popover e reabre o resumo, a menos que ela tenha levado a outra aba."""
        self._navegou = False
        fn()
        if not self._navegou and self._ancora:
            self._abrir_dia(data)

    # ---------- eventos e detalhes ----------
    def _tenta(self, fn, *args):
        try:
            fn(*args)
        except ValueError as e:
            QMessageBox.warning(self, "Calendário", str(e))
        self.atualizar()

    def _novo(self, data):
        d = DialogoEvento(self.ctx, data=data)
        if d.exec():
            dados = d.dados()
            self._tenta(lambda: self.ctx.calendario.criar_evento(dados.pop("titulo"), dados.pop("data"), dados.pop("categoria"), **dados))

    def _editar_evento(self, id):
        d = DialogoEvento(self.ctx, self.ctx.calendario.obter_evento(id))
        if d.exec():
            self._tenta(lambda: self.ctx.calendario.editar_evento(id, **d.dados()))

    def _excluir_evento(self, id):
        if QMessageBox.question(self, "Excluir evento", "Excluir este evento? A ação não pode ser desfeita.") \
                == QMessageBox.StandardButton.Yes:
            self._tenta(self.ctx.calendario.excluir_evento, id)

    def _editar_tarefa(self, id):
        d = DialogoTarefa(self.ctx, self.ctx.tarefas.r.obter(id))
        if d.exec():
            self._tenta(lambda: self.ctx.tarefas.editar(id, **d.dados()))  # altera o registro ORIGINAL da tarefa

    def _ir_semana(self, data):
        self._navegou = True
        self.abrir_semana(data)

    def detalhes(self, it):
        linhas = [f"<b>{it['titulo']}</b>", f"Tipo: {it['tipo_nome']}" + (" (originada da Minha Semana)" if it["origem"] == "tarefa" else ""),
                  f"Data: {fmt(it['data'])}" + (f" às {it['hora']}" + (f"–{it['hora_fim']}" if it["hora_fim"] else "") if it["hora"] else ""),
                  f"Disciplina: {it['disciplina_nome'] or '—'}"]
        if it["origem"] == "tarefa":
            linhas += [f"Prioridade: {NOME_PRIO[it['prioridade']]}", f"Status: {NOME_STATUS[it['status']]}"]
        elif it["local"]:
            linhas.append(f"Local: {it['local']}")
        if it["descricao"]:
            linhas.append(f"Descrição: {it['descricao']}")
        box = QMessageBox(self)
        box.setWindowTitle("Detalhes")
        box.setText("<br>".join(linhas))
        acoes = {}
        if it["origem"] == "tarefa":
            acoes[box.addButton("Editar tarefa", QMessageBox.ButtonRole.ActionRole)] = lambda: self._editar_tarefa(it["id"])
            acoes[box.addButton("Alterar categoria", QMessageBox.ButtonRole.ActionRole)] = lambda: self._menu_tipo(it, QCursor.pos())
            if self.abrir_semana:
                acoes[box.addButton("Ver na Minha Semana", QMessageBox.ButtonRole.ActionRole)] = lambda: self._ir_semana(it["data"])
        else:
            acoes[box.addButton("Editar", QMessageBox.ButtonRole.ActionRole)] = lambda: self._editar_evento(it["id"])
            acoes[box.addButton("Excluir", QMessageBox.ButtonRole.DestructiveRole)] = lambda: self._excluir_evento(it["id"])
        box.addButton("Fechar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        fn = acoes.get(box.clickedButton())
        if fn:
            fn()
