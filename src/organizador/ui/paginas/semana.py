from datetime import date, timedelta
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QFrame, QMessageBox, QHBoxLayout, QMenu, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout,
                               QWidget)
from organizador.ui.componentes.base import rotulo
from organizador.ui.componentes.dialogo_data import DialogoData
from organizador.ui.componentes.dialogo_tarefa import DialogoTarefa
from organizador.ui.componentes.icones import RotuloIcone, com_icone, icone_texto, qicone
from organizador.ui.componentes.fluxo import FlowLayout
from organizador.ui.componentes.texto import TextoLimitado
from organizador.ui.tema import semana_visual as V
from organizador.ui.tema.semana_visual import COR_PRIO, S
from organizador.ui.tema.tarefas_visual import etiqueta_status
from organizador.utilitarios.datas import fmt, hoje
from organizador.ui.paginas.semana_componentes import DIAS, CURTO, NOME_PRIO, NOME_STATUS, NOME_CARGA, limpar, msg, link, dias_txt, CardTarefa, MESES_ABREV, pl, flat, _pill
from organizador.ui.paginas.semana_montagem import MontagemSemana


class PaginaSemana(MontagemSemana, QWidget):
    def __init__(self, ctx, navegar=None):
        super().__init__()
        self.setObjectName("pagina")
        self.nav = navegar
        self.ctx, self.ref = ctx, date.today()
        self.exp = {"a": False, "p": False, "z": False}  # "Ver todas" de cada painel; "p" = seção de pendências aberta
        self._pronto, self._est = False, None
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        rol = QScrollArea()  # rolagem vertical natural da página; só aparece quando o conteúdo não cabe
        rol.setWidgetResizable(True)
        rol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        cont = QWidget()
        cont.setObjectName("pagina")
        rol.setWidget(cont)
        raiz.addWidget(rol)
        self.rol = rol
        self.v = v = QVBoxLayout(cont)
        v.setContentsMargins(24, 18, 24, 16)
        v.setSpacing(14)
        v.addWidget(self._cabecalho())
        v.addWidget(self._barra_nav())
        v.addWidget(self._planejamento(), 1)  # só o planejamento estica: é ele que absorve a altura sobrando
        v.addLayout(self._paineis())
        v.addWidget(self._secao_pendencias())

    def _limite(self):
        return V.itens_visiveis(self.height())

    # ================= navegação / filtros =================
    def _mover(self, dias):
        self.ref = date.today() if dias == 0 else self.ref + timedelta(days=dias)
        self.atualizar()

    def _alt(self, k):
        self.exp[k] = not self.exp[k]
        self.atualizar()

    def _passa(self, t):
        d, p = self.f_disc.currentData(), self.f_prio.currentData()
        if d == "sem":
            if t["disciplina_id"]:
                return False
        elif d is not None and t["disciplina_id"] != d:
            return False
        return p is None or t["prioridade"] == p

    def _menu_btn(self, itens):
        m = QToolButton()
        com_icone(m, "mais", S["tx2"], 18)
        m.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(m)
        for txt, fn in itens:
            menu.addAction(txt, lambda *_, f=fn: f())
        m.setMenu(menu)
        return flat(m)

    def _itens_menu(self, t):
        i, feita = t["id"], t["status"] == "concluida"
        return [("Reabrir" if feita else "Concluir", lambda i=i, f=feita: self._acao(i, "reabrir" if f else "concluir")),
                ("Editar", lambda i=i: self._editar(i)),
                *([] if feita else [("Estudar no Foco", lambda i=i: self._focar(i)),
                                    ("Iniciar foco agora", lambda i=i: self._focar(i, True))]),
                ("Adiar 1 dia", lambda i=i: self._acao(i, "adiar", 1)),
                ("Mover para a próxima semana", lambda i=i: self._acao(i, "adiar", 7)),
                ("Reprogramar para outro dia...", lambda i=i: self._reprogramar(i)),
                ("Mover para a lixeira", lambda i=i: self._acao(i, "lixeira"))]

    # ================= atualização =================
    def _filtros_popular(self, disc):
        atual = self.f_disc.currentData()
        self.f_disc.blockSignals(True)
        self.f_disc.clear()
        livro = qicone("disciplinas", S["tx2"])
        self.f_disc.addItem(livro, "Todas as disciplinas", None)
        for d in disc.values():
            self.f_disc.addItem(qicone("disciplinas", d["cor"]), d["nome"], d["id"])
        self.f_disc.addItem(livro, "Sem disciplina", "sem")
        i = self.f_disc.findData(atual)
        self.f_disc.setCurrentIndex(i if i >= 0 else 0)
        self.f_disc.blockSignals(False)

    def atualizar(self):
        s, h = self.ctx, hoje()
        r = s.semana.semana(self.ref, h)
        self.periodo.setText(f"{fmt(r['inicio'])} – {fmt(r['fim'])}")
        disc = {d["id"]: d for d in s.disciplinas.listar()}
        cats = {c["id"]: c for c in s.categorias.listar()}
        self._filtros_popular(disc)
        tot, conc = r["total"], r["concluidas"]  # o indicador é da semana inteira: não muda com os filtros
        self.ind_total.setText(f"{pl(tot, 'tarefa', 'tarefas')} no total")
        self.ind_det.setText(f"{pl(conc, 'concluída', 'concluídas')} · {pl(r['pendentes'], 'pendente', 'pendentes')}")
        self.donut.definir(conc, tot)
        self.ind_txt.parentWidget().setToolTip(f"{pl(tot, 'tarefa', 'tarefas')} no total · {pl(conc, 'concluída', 'concluídas')} · "
                                               f"{pl(r['pendentes'], 'pendente', 'pendentes')}")
        abrev = V.abreviar_dias(max(self.width(), 1))
        limpar(self.hl)
        for i, d in enumerate(r["dias"]):
            self.hl.addWidget(self._coluna(i, d, disc, cats, h, abrev), 1)
        lim = self._limite()
        # --- atenção (regra do serviço preservada; o filtro só esconde itens)
        limpar(self.la)
        at = [t for t in s.semana.paradas(h) if self._passa(t)]
        if not at:
            msg(self.la, "Nenhuma atividade parada. Bom ritmo!")
        for t in (at if self.exp["a"] else at[:lim]):
            motivo = f"{NOME_STATUS[t['status']]} há {dias_txt(t['dias_status'])}"
            if t["prazo"] and t["prazo"] < h:
                motivo += f" · Atrasada há {dias_txt((date.fromisoformat(h) - date.fromisoformat(t['prazo'])).days)}"
            self.la.addWidget(self._item(t, disc, motivo, S["atencao"], com_prazo=True))
        self._rodape(self.ver_a, self.mais_a, len(at), lim, "a", "atividade", "atividades")
        # --- próximos prazos
        limpar(self.lz)
        pz = [t for t in s.semana.proximos_prazos(h, 12) if self._passa(t)]
        if not pz:
            msg(self.lz, "Nenhum prazo futuro. Defina prazos nas suas tarefas.")
        for t in (pz if self.exp["z"] else pz[:lim]):
            self.lz.addWidget(self._item_prazo(t, disc, h))
        self._rodape(self.ver_z, self.mais_z, len(pz), lim, "z", "prazo", "prazos")
        # --- pendências de semanas anteriores (recolhível)
        limpar(self.lpd)
        pe = [t for t in s.semana.pendencias_anteriores(h, self.ord.currentData() or "prioridade") if self._passa(t)]
        self.pend_num.setText(str(len(pe)) if pe else "")
        self.pend_num.setVisible(bool(pe))
        self.pend_qtd.setText(("pendência" if len(pe) == 1 else "pendências") if pe else "Nenhuma pendência")
        aberta = self.exp["p"] and bool(pe)
        self.pend_corpo.setVisible(aberta)
        self.ver_p.setVisible(bool(pe))
        self.ver_p.setText("Recolher" if aberta else "Expandir")
        com_icone(self.ver_p, "recolher" if aberta else "expandir", S["anterior"], 14)
        if aberta:
            for t in pe:
                self.lpd.addWidget(self._item_pend(t, disc))
        self._pronto = True

    def _rodape(self, ver, mais, total, lim, k, um, varios):
        """'Ver todas' + '+ N atividades' quando há mais itens do que os exibidos."""
        extra = total - lim
        ver.setVisible(total > lim)
        ver.setText("Mostrar menos" if self.exp[k] else "Ver todas →")
        mais.setVisible(extra > 0 and not self.exp[k])
        mais.setText(f"+ {extra} {um if extra == 1 else varios}" if extra > 0 else "")

    # ================= componentes =================
    def _coluna(self, i, d, disc, cats, h, abrev):
        tarefas = [t for t in d["tarefas"] if self._passa(t)]
        n, hoje_ = len(tarefas), d["data"] == h
        col = QFrame()
        col.setObjectName("dia")
        col.setProperty("hoje", hoje_)
        col.setProperty("tem", bool(n))
        col.setMinimumWidth(V.LARGURA_COLUNA_MIN)
        col.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        col.tarefas_ids = [t["id"] for t in tarefas]
        v = QVBoxLayout(col)
        v.setContentsMargins(9, 10, 6, 8)
        v.setSpacing(5)
        topo = QHBoxLayout()
        topo.setSpacing(4)
        nome = rotulo(CURTO[i] if abrev else DIAS[i].split("-")[0], "secao")
        nome.setToolTip(DIAS[i])
        topo.addWidget(nome)
        if hoje_:
            hj = _pill("Hoje", S["hoje"])
            hj.setMinimumWidth(hj.sizeHint().width())  # "Hoje" nunca vira "…"
            topo.addWidget(hj)
        topo.addStretch()
        v.addLayout(topo)
        data = rotulo(f"{date.fromisoformat(d['data']):%d/%m}", "apoio", "mut")
        cnt = rotulo(pl(n, "tarefa", "tarefas"), "apoio", "ok" if n else "mut", "medio" if n else None)
        cnt.setToolTip(NOME_CARGA[d["carga"]] + " neste dia")
        v.addWidget(data)
        v.addWidget(cnt)
        # lista rolável SÓ deste dia: cabeçalho e "+ Adicionar" ficam sempre visíveis
        rol = QScrollArea()
        rol.setWidgetResizable(True)
        rol.setFrameShape(QFrame.Shape.NoFrame)
        rol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rol.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        corpo = QWidget()
        vc = QVBoxLayout(corpo)
        vc.setContentsMargins(0, 2, 0, 2)
        vc.setSpacing(6)
        if not tarefas:
            vc.addStretch()
            vc.addWidget(RotuloIcone("vazio_dia", S["tx3"], 26))
            l = rotulo("Nenhuma tarefa\nprogramada", "apoio", "mut")
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vc.addWidget(l)
            vc.addStretch()
        com = [t for t in tarefas if t.get("hora")]
        sem = [t for t in tarefas if not t.get("hora")]
        for t in com:
            vc.addWidget(self._card(t, disc, cats, h))
        if sem:
            if com:
                sl = rotulo("SEM HORÁRIO", "legenda", "fraco", "forte")
                vc.addWidget(sl)
            for t in sem:
                vc.addWidget(self._card(t, disc, cats, h))
        if tarefas:
            vc.addStretch()
        rol.setWidget(corpo)
        v.addWidget(rol, 1)
        add = link("+ Adicionar", lambda dt=d["data"]: self._nova(dt))
        add.setToolTip(f"Nova tarefa em {DIAS[i].lower()} ({date.fromisoformat(d['data']):%d/%m})")
        v.addWidget(add)
        return col

    def _card(self, t, disc, cats, h):
        i, feita = t["id"], t["status"] == "concluida"
        ref = disc.get(t["disciplina_id"]) or cats.get(t["categoria_id"])
        cor = ref["cor"] if ref else S["tx3"]  # barra lateral = cor da disciplina/categoria (não confunde com prioridade/status)
        verde = QColor(S["ok"])
        c = CardTarefa(fundo=QColor(verde.red(), verde.green(), verde.blue(), 12) if feita else S["cartao"],
                       borda=QColor(verde.red(), verde.green(), verde.blue(), 70) if feita else S["borda"],
                       barra=S["ok"] if feita else cor, raio=9)
        c.setToolTip(t["titulo"] + "\nClique para ver detalhes / editar")
        c.setMinimumHeight(74)
        c.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        c.clicado.connect(lambda i=i: self._editar(i))
        v = QVBoxLayout(c)
        v.setContentsMargins(8, 6, 2, 6)
        v.setSpacing(2)
        topo = QHBoxLayout()
        topo.setSpacing(4)
        if feita:
            topo.addWidget(RotuloIcone("concluidas", S["ok"], 14))
        hora = rotulo(t["hora"] or "", "apoio", "fraco" if feita else "normal", "forte")
        topo.addWidget(hora)
        topo.addStretch()
        mb = self._menu_btn(self._itens_menu(t))  # menu no canto: não disputa largura com as etiquetas
        mb.setFixedWidth(22)
        mb.setProperty("compacto", True)
        mb.setIconSize(QSize(16, 16))
        mb.setToolTip("Ações da tarefa")
        topo.addWidget(mb)
        v.addLayout(topo)
        # título: até 3 linhas, depois "…" (o completo fica no tooltip do cartão)
        v.addWidget(TextoLimitado(t["titulo"], linhas=3, negrito=not feita, riscado=feita, tamanho=13,
                                  cor=S["tx3"] if feita else S["tx"]))
        if ref:
            sub = rotulo(ref["nome"], "legenda", "mut", elidir=True)
            v.addWidget(sub)
        # etiquetas nunca encolhem: quando não cabem lado a lado, passam para a linha de baixo
        caixa = QWidget()
        caixa.setProperty("sup", "transparente")
        fl = FlowLayout(caixa, 4, 4, encolher=True)
        fl.addWidget(_pill(NOME_PRIO[t["prioridade"]], COR_PRIO[t["prioridade"]]))
        est = etiqueta_status(t, h)  # regra única (tarefas_visual): status só quando agrega informação
        if est:
            fl.addWidget(_pill(est[0], est[1]))
        v.addWidget(caixa)
        return c

    def _item(self, t, disc, motivo, faixa, com_prazo=False, extras=()):
        """Item dos painéis (atenção/pendências): faixa lateral, nome, 'disciplina · motivo', prioridade, prazo e menu."""
        w = CardTarefa(barra=faixa)
        w.setToolTip(t["titulo"] + "\nClique para ver detalhes / editar")
        w.setMinimumHeight(60)
        w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        w.clicado.connect(lambda i=t["id"]: self._editar(i))
        hl = QHBoxLayout(w)
        hl.setContentsMargins(12, 7, 6, 7)
        hl.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(1)
        tt = rotulo(t["titulo"], "corpo", peso="forte", elidir=True)  # uma linha, como nos Próximos prazos (altura previsível)
        d = disc.get(t["disciplina_id"])
        s = rotulo((d["nome"] + " · " if d else "") + motivo, "apoio", "mut", elidir=True)
        col.addWidget(tt)
        col.addWidget(s)
        hl.addLayout(col, 1)
        hl.addWidget(_pill(NOME_PRIO[t["prioridade"]], COR_PRIO[t["prioridade"]]))
        if com_prazo and t["prazo"]:
            pz, _ = icone_texto("prazo", fmt(t["prazo"]), S["tx2"], 13)
            hl.addWidget(pz)
        for x in extras:
            hl.addWidget(x)
        hl.addWidget(self._menu_btn(self._itens_menu(t)))
        return w

    def _item_pend(self, t, disc):
        ok = QToolButton()
        ok.setToolTip("Concluir")
        ok.clicked.connect(lambda _=False, i=t["id"]: self._acao(i, "concluir"))
        orig = f" · prazo original {fmt(t['prazo_original'])}" if t.get("prazo_original") and t["prazo_original"] != t["prazo"] else ""
        return self._item(t, disc, f"Vencido em {fmt(t['prazo'])[:5]} · {dias_txt(t['atraso'])} de atraso{orig}", S["anterior"],
                          extras=(com_icone(flat(ok), "concluir", S["ok"], 16),))

    def _item_prazo(self, t, disc, h):
        """Bloco de data (dia/mês) | nome em destaque + disciplina | prioridade | menu."""
        dt = date.fromisoformat(t["prazo"])
        dias = (dt - date.fromisoformat(h)).days
        x = disc.get(t["disciplina_id"])
        w = CardTarefa()
        w.setToolTip(t["titulo"] + "\nClique para ver detalhes / editar")
        w.setMinimumHeight(60)
        w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        w.clicado.connect(lambda i=t["id"]: self._editar(i))
        hl = QHBoxLayout(w)
        hl.setContentsMargins(10, 7, 6, 7)
        hl.setSpacing(10)
        bloco = QFrame()
        bloco.setObjectName("blocoData")
        bloco.setFixedSize(46, 46)
        vb = QVBoxLayout(bloco)
        vb.setContentsMargins(0, 4, 0, 4)
        vb.setSpacing(0)
        for txt_, papel, tom in ((f"{dt.day:02d}", "secao", None), (MESES_ABREV[dt.month - 1], "legenda", "roxo")):
            r_ = rotulo(txt_, papel, tom)
            r_.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vb.addWidget(r_)
        col = QVBoxLayout()
        col.setSpacing(1)
        # uma linha cada, cortando com "…": altura previsível (com quebra de linha os itens se sobrepunham no painel)
        tt = rotulo(t["titulo"], "corpo", peso="medio", elidir=True)
        s = rotulo((x["nome"] + " · " if x else "") + ("Hoje" if dias == 0 else f"Em {dias_txt(dias)}") + (f" · {t['hora']}" if t.get("hora") else ""),
                   "apoio", "mut", elidir=True)
        col.addWidget(tt)
        col.addWidget(s)
        hl.addWidget(bloco, 0, Qt.AlignmentFlag.AlignVCenter)
        hl.addLayout(col, 1)
        hl.addWidget(_pill(NOME_PRIO[t["prioridade"]], COR_PRIO[t["prioridade"]]))
        hl.addWidget(self._menu_btn(self._itens_menu(t)))
        return w

    # ---------- ações (sempre sobre o mesmo registro) ----------
    def _acao(self, i, nome, *args):
        a = self.ctx.foco.ativa()
        if nome in ("concluir", "lixeira") and a and a["tipo"] == "foco" and a["tarefa_id"] == i:
            if QMessageBox.question(self, "Foco em andamento", "Há uma sessão de foco em andamento para esta tarefa. "
                                    "Ela não será interrompida e continuará registrada. Continuar?") != QMessageBox.StandardButton.Yes:
                return
        getattr(self.ctx.tarefas, nome)(i, *args)
        self.atualizar()

    def _editar(self, i):
        d = DialogoTarefa(self.ctx, self.ctx.tarefas.r.obter(i))
        if d.exec():
            self.ctx.tarefas.editar(i, **d.dados())
            self.atualizar()

    def _focar(self, i, iniciar=False):
        """Escolhe a tarefa (pelo ID original) como alvo do Foco e abre a aba Foco; `iniciar` já começa a sessão."""
        atual = self.ctx.foco.ativa()
        if not (atual and atual["tipo"] == "foco" and atual["tarefa_id"] == i):  # já é a sessão desta tarefa
            try:
                self.ctx.foco.selecionar(i)
                if iniciar:
                    self.ctx.foco.iniciar(tarefa_id=i)
            except ValueError as e:
                return QMessageBox.information(self, "Foco", str(e))
        if self.nav:
            self.nav(5)
    def _reprogramar(self, i):
        d = DialogoData()
        if d.exec():
            self.ctx.tarefas.editar(i, prazo=d.data())
            self.atualizar()

    def _nova(self, data=None):
        d = DialogoTarefa(self.ctx, {"prazo": data} if data else None)
        if d.exec():
            self.ctx.tarefas.criar(**d.dados())
            self.atualizar()
