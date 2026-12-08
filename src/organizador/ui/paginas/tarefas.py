from PySide6.QtCore import QTimer, Qt, Slot
from PySide6.QtWidgets import (QHBoxLayout, QMenu, QMessageBox, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget)
from organizador.ui.componentes.base import marcar, rotulo, tom_de
from organizador.ui.componentes.dialogo_tarefa import PRIO, STATUS, DialogoTarefa
from organizador.ui.componentes.icones import RotuloIcone, com_icone, icone_texto, qicone
from organizador.ui.tema import tarefas_visual as T
from organizador.ui.tema.paleta import P
from organizador.ui.tema.semana_visual import COR_PRIO, S
from organizador.utilitarios.datas import hoje
from organizador.ui.paginas.tarefas_componentes import NOME_STATUS, NOME_PRIO, COR_ESTADO_PRAZO, _pilula, _quadro, CartaoLinha, _envolver, _tem, _esc
from organizador.ui.paginas.tarefas_montagem import MontagemTarefas


class PaginaTarefas(MontagemTarefas, QWidget):
    def __init__(self, ctx, navegar=None):
        super().__init__()
        self.setObjectName("pagina")
        self.ctx, self.nav = ctx, navegar
        self.sel, self._ancora, self._ordem_ids, self._cards = [], None, [], {}
        self.rapido, self.ordem, self.limite = "todas", "prazo", T.MAX_CARTOES
        self.vis, self._disc, self._nomes, self._tipos, self.total_sem_filtro = [], {}, {}, {"tarefa": ("Tarefa", None)}, 0
        self._est, self._pronto = None, False
        self.f_cat, self._disc_pend = None, None  # filtro por categoria (vindo da aba Disciplinas) e disciplina a selecionar
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(24, 18, 24, 16)
        self.v.setSpacing(12)
        self.v.addWidget(self._cabecalho())
        self.v.addLayout(self._navegacao())
        self.v.addWidget(self._filtros())
        self.v.addWidget(self._lista(), 1)  # a lista é o que estica; a barra inferior fica sempre visível
        self.v.addWidget(self._barra())

    # ================= filtros =================
    def _set_rapido(self, k):
        self.rapido = k
        self.f_status.blockSignals(True)
        self.f_status.setCurrentIndex(0)  # rápido e status detalhado nunca se contradizem
        self.f_status.blockSignals(False)
        self._mudou_filtro()

    def _status_escolhido(self):
        if self.f_status.currentData() is not None:
            self.rapido = "todas"
        self._mudou_filtro()

    def _set_ordem(self, k):
        self.ordem = k
        self._mudou_filtro()

    def _mudou_filtro(self):
        self.limite = T.MAX_CARTOES
        if self._pronto:
            self.atualizar()

    def _limpar_filtros(self):
        for x in (self.busca, self.f_disc, self.f_prio, self.f_status):
            x.blockSignals(True)
        self.busca.clear()
        for c in (self.f_disc, self.f_prio, self.f_status):
            c.setCurrentIndex(0)
        for x in (self.busca, self.f_disc, self.f_prio, self.f_status):
            x.blockSignals(False)
        self.rapido, self.f_cat = "todas", None
        self.atualizar()

    @Slot()

    def _limpar_categoria(self):
        self.f_cat = None
        self._mudou_filtro()

    def filtrar_disciplina_categoria(self, disciplina_id, categoria_id=None):
        """Atalho da aba Disciplinas: mostra as tarefas da disciplina (e da categoria, se houver), sem outros filtros.
        A seleção do combo é aplicada na próxima atualização, quando a lista de disciplinas já existe."""
        self.filtrar(None)
        self._disc_pend, self.f_cat = disciplina_id, categoria_id

    def filtrar(self, status):
        """Atalhos da tela Início ('abertas', 'atrasadas', 'concluida', None ou um status): limpa os demais filtros."""
        rap, st = T.rapido_de_status(status)
        for x in (self.busca, self.f_disc, self.f_prio, self.f_status):
            x.blockSignals(True)
        self.busca.clear()
        self.f_disc.setCurrentIndex(0)
        self.f_prio.setCurrentIndex(0)
        self.f_status.setCurrentIndex(max(self.f_status.findData(st), 0))
        for x in (self.busca, self.f_disc, self.f_prio, self.f_status):
            x.blockSignals(False)
        self.b_lixeira.blockSignals(True)
        self.b_lixeira.setChecked(False)
        self.b_lixeira.blockSignals(False)
        self.rapido, self.f_cat, self._disc_pend = rap, None, None

    # ================= atualização =================
    def _disc_combo(self, discs):
        atual = self._disc_pend if self._disc_pend is not None else self.f_disc.currentData()
        self._disc_pend = None
        self.f_disc.blockSignals(True)
        self.f_disc.clear()
        self.f_disc.addItem(qicone("disciplinas", S["tx2"]), "Todas as disciplinas", None)
        for d in discs:
            self.f_disc.addItem(qicone("disciplinas", d["cor"]), d["nome"] + ("  (arquivada)" if d.get("arquivada") else ""), d["id"])
        self.f_disc.setCurrentIndex(max(self.f_disc.findData(atual), 0))
        self.f_disc.blockSignals(False)

    def atualizar(self):
        h = hoje()
        discs = self.ctx.disciplinas.listar()
        self._disc, self._nomes = {d["id"]: d for d in discs}, {d["id"]: d["nome"] for d in discs}
        self._tipos = {"tarefa": ("Tarefa", None), **{c["chave"]: (c["nome"], c["cor"]) for c in self.ctx.calendario.categorias()}}
        self._disc_combo(discs)
        ativas = self.ctx.tarefas.listar()  # nunca inclui a lixeira
        lixo = self.ctx.tarefas.listar(lixeira=True)
        for k, v in T.indicadores(ativas, h).items():  # indicadores = todas as tarefas reais, sem filtros
            self.ind_num[k].setText(str(v))
        lx = self.b_lixeira.isChecked()
        self.b_lixeira.setText(f"Lixeira ({len(lixo)})" if lixo else "Lixeira")
        com_icone(self.b_lixeira, "lixeira", S["tx"])
        base = lixo if lx else ativas
        did, prio, q = self.f_disc.currentData(), self.f_prio.currentData(), self.busca.text()
        cat = self.ctx.categorias.obter(self.f_cat) if self.f_cat is not None else None
        if self.f_cat is not None and not cat:
            self.f_cat = None  # categoria removida enquanto o filtro estava ativo
        self.chip_cat.setVisible(cat is not None)
        if cat:
            self.chip_cat.definir(f"Categoria: {cat['nome']}", cat["cor"])
        base = [t for t in base if (did is None or t["disciplina_id"] == did) and (prio is None or t["prioridade"] == prio)
                and (self.f_cat is None or t["categoria_id"] == self.f_cat) and T.casa_busca(t, q, self._nomes.get(t["disciplina_id"], ""))]
        cont = T.contagens_rapidas(base, h)
        for k, rot, simb, cor in T.RAPIDOS:
            b = self.b_rapido[k]
            b.setText(f"{rot}  {cont[k]}")
            ativo = k == self.rapido and not lx
            com_icone(b, simb, P["sobre_acao"] if ativo else cor, 16)
            b.setEnabled(not lx)
            b.setChecked(k == self.rapido and not lx)
            if b.property("variante") != "rapido":
                marcar(b, variante="rapido", rapido=k)
        st = self.f_status.currentData()
        vis = base if lx else [t for t in base if T.passa_rapido(t, self.rapido, h) and (st is None or t["status"] == st)]
        self.vis = T.ordenar(vis, self.ordem, self._nomes)
        self.total_sem_filtro = len(lixo) if lx else len(ativas)
        self.b_ordem.setText(dict(T.ORDENS)[self.ordem])
        com_icone(self.b_ordem, "ordenar", S["tx"])
        self.b_ordem.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        marcar(self.b_ordem, variante="filtro", ativo=False)
        marcar(self.b_lixeira, variante="filtro", ativo=self.b_lixeira.isChecked())
        self._renderizar()
        self._pronto = True

    def _renderizar(self):
        h, duas = hoje(), T.cartao_duas_linhas(max(self.width(), 1))
        barra = self.rol.verticalScrollBar()
        pos = barra.value()
        while self.lista.count():
            it = self.lista.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._cards = {}
        mostradas = self.vis[:self.limite]
        for t in mostradas:
            c = self._cartao(t, h, duas)
            self._cards[t["id"]] = c
            self.lista.addWidget(c)
        if len(self.vis) > len(mostradas):
            mais = QPushButton(f"Mostrar mais ({len(self.vis) - len(mostradas)} restantes)")
            mais.clicked.connect(lambda _=False: self._mostrar_mais())
            self.lista.addWidget(mais)
        if not self.vis:
            self.lista.addStretch()
            self._vazio()
        self.lista.addStretch()
        self._ordem_ids = [t["id"] for t in self.vis]
        self.sel = [i for i in self.sel if i in self._ordem_ids]  # a seleção sobrevive às atualizações
        if self._ancora not in self._ordem_ids:
            self._ancora = self.sel[-1] if self.sel else None
        self._aplicar_selecao()
        QTimer.singleShot(0, lambda: barra.setValue(pos))

    def _mostrar_mais(self):
        self.limite += T.MAX_CARTOES
        self._renderizar()

    def _vazio(self):
        lx = self.b_lixeira.isChecked()
        if self.total_sem_filtro == 0:
            ic, msg = "lixeira" if lx else "vazio_tarefas", ("A lixeira está vazia." if lx else "Nenhuma tarefa cadastrada ainda.\nUse “Nova tarefa” para começar.")
        else:
            ic, msg = "buscar", "Nenhuma tarefa encontrada com os filtros atuais."
        self.lista.addWidget(RotuloIcone(ic, S["tx3"], 36))
        l = rotulo(msg, "corpo", "mut")
        l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lista.addWidget(l)
        if self.total_sem_filtro:
            b = QPushButton("Limpar filtros")
            b.clicked.connect(lambda _=False: self._limpar_filtros())
            self.lista.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)

    def _cartao(self, t, h, duas):
        d = self._disc.get(t["disciplina_id"])
        nome_tipo, cor_tipo = self._tipos.get(t.get("tipo") or "tarefa", ("Tarefa", None))
        cor = d["cor"] if d else (cor_tipo or S["tx3"])  # barra = disciplina; sem disciplina = categoria; senão neutra
        feita = t["status"] == "concluida"
        c = CartaoLinha(t["id"], cor)
        c.setToolTip(t["titulo"] + (f"\n{d['nome']}" if d else "") + "\nClique para selecionar · duplo clique para editar")
        c.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        alt = T.altura_cartao(max(self.width(), 1))
        c.setMinimumHeight(alt if alt else 64)
        c.clicado.connect(self._clicou)
        c.duplo.connect(self._editar_id)
        # --- células
        ic = _quadro(T.ICONE_TIPO.get(t.get("tipo") or "tarefa", T.ICONE_TIPO["tarefa"]), S["ok"] if feita else (cor_tipo or cor), 38)
        ic.setToolTip(nome_tipo)
        tit = rotulo(t["titulo"], "corpo", "fraco" if feita else "normal", "forte", quebra=True, riscado=feita)
        tit.setTextFormat(Qt.TextFormat.PlainText)
        sub = rotulo(d["nome"] if d else "Sem disciplina", "apoio", "mut", quebra=True)
        sub.setTextFormat(Qt.TextFormat.PlainText)
        nome = QWidget()
        vn = QVBoxLayout(nome)
        vn.setContentsMargins(0, 0, 0, 0)
        vn.setSpacing(1)
        vn.addWidget(tit)
        vn.addWidget(sub)
        data, rel, est = T.prazo_info(t, h)
        cp = COR_ESTADO_PRAZO[est]
        prazo = QWidget()
        vp = QVBoxLayout(prazo)
        vp.setContentsMargins(0, 0, 0, 0)
        vp.setSpacing(1)
        cor_data = cp if est in ("atrasado", "hoje", "sem") else S["tx"]
        if est != "sem":
            ld, _ = icone_texto("prazo", data, cor_data, 14, "compacto", "medio", 6)
        else:
            ld = rotulo(data, "compacto", tom_de(cor_data), "medio")
        vp.addWidget(ld)
        if rel:
            lr = rotulo(rel, "apoio", tom_de(cp) if est in ("atrasado", "hoje") else "mut")
            vp.addWidget(lr)
        pri = _envolver(_pilula(NOME_PRIO[t["prioridade"]], COR_PRIO[t["prioridade"]], icone="prioridade"))
        est_ = T.etiqueta_status(t, h)  # "a fazer" no prazo não leva etiqueta (estado padrão); atrasada sim
        sta = _envolver(_pilula(est_[0], est_[1], icone=est_[2]) if est_ else QWidget())
        menu = self._menu_btn(t)
        if duas:  # janela pequena: duas linhas, nada cortado
            v = QVBoxLayout(c)
            v.setContentsMargins(12, 9, 6, 9)
            v.setSpacing(7)
            l1 = QHBoxLayout()
            l1.setSpacing(10)
            l1.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
            l1.addWidget(nome, 1)
            l1.addWidget(menu, 0, Qt.AlignmentFlag.AlignTop)
            l2 = QHBoxLayout()
            l2.setSpacing(8)
            l2.addSpacing(48)
            l2.addWidget(prazo)
            l2.addStretch()
            l2.addWidget(pri)
            l2.addWidget(sta)
            v.addLayout(l1)
            v.addLayout(l2)
        else:  # proporções 7 / 43 / 17 / 13 / 15 / 5: a política 'Ignored' faz as colunas alinharem entre cartões
            hl = QHBoxLayout(c)
            hl.setContentsMargins(12, 8, 6, 8)
            hl.setSpacing(10)
            for w, s, mn in ((ic, T.PROPORCOES[0], 40), (nome, T.PROPORCOES[1], 150), (prazo, T.PROPORCOES[2], 118),
                             (pri, T.PROPORCOES[3], 100), (sta, T.PROPORCOES[4], 140), (menu, T.PROPORCOES[5], 32)):
                w.setSizePolicy(QSizePolicy.Policy.Ignored, w.sizePolicy().verticalPolicy())
                w.setMinimumWidth(mn)
                hl.addWidget(w, s, Qt.AlignmentFlag.AlignVCenter)
        return c

    # ================= menu individual =================
    def _menu_spec(self, t):
        """Estrutura do menu (testável): lista de (texto, ação | sublista). Todas as ações usam o registro ORIGINAL."""
        i, feita = t["id"], t["status"] == "concluida"
        if self.b_lixeira.isChecked():
            return [("Restaurar", lambda i=i: self._uma(i, self.ctx.tarefas.restaurar)),
                    ("Excluir definitivamente", lambda i=i: self._excluir_def([i]))]
        pode_foco = t["status"] in T.ABERTAS
        return [("Visualizar detalhes", lambda i=i: self._detalhes(i)),
                ("Editar tarefa", lambda i=i: self._editar_id(i)),
                ("Alterar status", [(n, lambda i=i, v=v: self._uma(i, self.ctx.tarefas.editar, status=v)) for n, v in STATUS]),
                ("Alterar prioridade", [(n, lambda i=i, v=v: self._uma(i, self.ctx.tarefas.editar, prioridade=v)) for n, v in PRIO]),
                ("Alterar categoria", [(n, lambda i=i, k=k: self._uma(i, self.ctx.tarefas.alterar_tipo, k)) for k, (n, _c) in self._tipos.items()]),
                ("Reabrir" if feita else "Concluir", lambda i=i, f=feita: self._uma(i, self.ctx.tarefas.reabrir if f else self.ctx.tarefas.concluir)),
                *([("Iniciar no Foco", lambda i=i: self._foco(i))] if pode_foco else []),
                ("Adiar 1 dia", lambda i=i: self._uma(i, self.ctx.tarefas.adiar, 1)),
                ("Duplicar", lambda i=i: self._uma(i, self.ctx.tarefas.duplicar)),
                ("Mover para lixeira", lambda i=i: self._uma(i, self.ctx.tarefas.lixeira))]

    def _menu_btn(self, t):
        b = QToolButton()
        com_icone(b, "mais", S["tx2"], 18)
        b.setToolTip("Ações")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        b.setProperty("variante", "fantasma")
        b.setAccessibleName("Ações da tarefa")
        m = QMenu(b)
        self._popular(m, self._menu_spec(t))
        b.setMenu(m)
        return b

    def _popular(self, menu, spec):
        for txt, acao in spec:
            if isinstance(acao, list):
                self._popular(menu.addMenu(txt), acao)
            else:
                menu.addAction(txt, lambda *_, f=acao: f())

    # ================= seleção =================
    @Slot(int, object)
    def _clicou(self, tid, mods):
        if _tem(mods, "ShiftModifier") and self._ancora is not None:
            self.sel = T.selecao_intervalo(self._ordem_ids, self._ancora, tid)
        elif _tem(mods, "ControlModifier"):
            self.sel = [i for i in self.sel if i != tid] if tid in self.sel else self.sel + [tid]
            self._ancora = tid
        else:
            self.sel, self._ancora = [tid], tid
        self._aplicar_selecao()  # selecionar NUNCA altera a tarefa

    def _selecionadas(self):
        por_id = {t["id"]: t for t in self.vis}
        return [por_id[i] for i in self.sel if i in por_id]

    def _aplicar_selecao(self):
        for i, c in self._cards.items():
            c.definir_sel(i in self.sel)
        ts, lx = self._selecionadas(), self.b_lixeira.isChecked()
        self.lbl_sel.setText(T.texto_selecao(len(ts)))
        hab = T.acoes_habilitadas(ts, lx)
        for k, (b, grupo) in self.b_acao.items():
            b.setVisible((grupo == "l") == lx)
            b.setEnabled(hab.get(k, False))
        reabrir = T.rotulo_alternar(ts) == "Reabrir"
        self.b_acao["alternar"][0].setText(T.rotulo_alternar(ts) + (" tarefas" if len(ts) > 1 else ""))
        com_icone(self.b_acao["alternar"][0], "restaurar" if reabrir else "concluir", S["tx"])

    # ================= ações =================
    def _uma(self, i, fn, *a, **k):
        try:
            fn(i, *a, **k)
        except ValueError as e:
            QMessageBox.warning(self, "Tarefas", str(e))
        self.atualizar()

    def _executar(self, nome):
        ts = self._selecionadas()
        if not ts:
            return
        s = self.ctx.tarefas
        if nome == "editar":
            return self._editar_id(ts[0]["id"])
        if nome == "excluir":
            return self._excluir_def([t["id"] for t in ts])
        if nome == "lixeira" and len(ts) > 1 and QMessageBox.question(
                self, "Lixeira", f"Mover {len(ts)} tarefas para a lixeira? Você pode restaurá-las depois.") != QMessageBox.StandardButton.Yes:
            return
        erros = []
        reabrir = T.rotulo_alternar(ts) == "Reabrir"
        for t in ts:
            try:
                if nome == "alternar":
                    if reabrir:
                        s.reabrir(t["id"])
                    elif t["status"] != "concluida":
                        s.concluir(t["id"])
                elif nome == "adiar":
                    s.adiar(t["id"], 1)
                elif nome == "duplicar":
                    s.duplicar(t["id"])
                elif nome == "lixeira":
                    s.lixeira(t["id"])
                elif nome == "restaurar":
                    s.restaurar(t["id"])
            except ValueError as e:
                erros.append(str(e))
        if erros:
            QMessageBox.warning(self, "Tarefas", "\n".join(erros))
        self.atualizar()

    def _excluir_def(self, ids):
        txt = "Excluir definitivamente esta tarefa?" if len(ids) == 1 else f"Excluir definitivamente {len(ids)} tarefas?"
        if QMessageBox.question(self, "Excluir", txt + " Isso não pode ser desfeito.") == QMessageBox.StandardButton.Yes:
            for i in ids:
                self.ctx.tarefas.excluir_definitivo(i)
            self.sel = [i for i in self.sel if i not in ids]
            self.atualizar()

    def _nova(self):
        d = DialogoTarefa(self.ctx)
        if d.exec():
            self.ctx.tarefas.criar(**d.dados())
            self.atualizar()

    @Slot(int)

    def _editar_id(self, i):
        d = DialogoTarefa(self.ctx, self.ctx.tarefas.r.obter(i))
        if d.exec():
            try:
                self.ctx.tarefas.editar(i, **d.dados())
            except ValueError as e:
                QMessageBox.warning(self, "Tarefas", str(e))
            self.atualizar()

    def _detalhes(self, i):
        t = self.ctx.tarefas.r.obter(i)
        if not t:
            return
        d = self._disc.get(t["disciplina_id"])
        data, rel, _e = T.prazo_info(t, hoje())
        est = self.ctx.foco.acumulado(i)["tempo_s"]
        linhas = [f"<b>{_esc(t['titulo'])}</b>", f"Disciplina: {_esc(d['nome']) if d else 'Sem disciplina'}",
                  f"Prazo: {data}" + (f" ({rel})" if rel else ""), f"Prioridade: {NOME_PRIO[t['prioridade']]}",
                  f"Status: {NOME_STATUS[t['status']]}", f"Categoria: {self._tipos.get(t.get('tipo') or 'tarefa', ('Tarefa',))[0]}",
                  f"Tempo estudado: {est // 3600} h {est % 3600 // 60:02d} min" if est >= 3600 else f"Tempo estudado: {est // 60} min"]
        if t.get("descricao"):
            linhas.append(f"<br>{_esc(t['descricao'])}")
        QMessageBox.information(self, "Detalhes da tarefa", "<br>".join(linhas))

    def _foco(self, i):
        """Inicia no Foco a MESMA tarefa e o MESMO cronômetro compartilhado (nenhuma cópia)."""
        a = self.ctx.foco.ativa()
        if not (a and a["tipo"] == "foco" and a["tarefa_id"] == i):
            try:
                self.ctx.foco.selecionar(i)
                self.ctx.foco.iniciar(tarefa_id=i)
            except ValueError as e:
                return QMessageBox.information(self, "Foco", str(e))
        if self.nav:
            self.nav(5)
