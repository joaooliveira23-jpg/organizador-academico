from datetime import date, datetime

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (QBoxLayout, QFrame, QGridLayout, QHBoxLayout, QProgressBar, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from organizador.ui.componentes.base import CabecalhoTela, marcar, rotulo
from organizador.ui.componentes.dialogo_tarefa import DialogoTarefa
from organizador.ui.componentes.etiquetas import COR_PRIO, etiqueta
from organizador.ui.componentes.icones import com_icone, icone_texto
from organizador.ui.paginas.semana_componentes import NOME_PRIO, Cartao, limpar, link, msg, painel
from organizador.ui.tema.paleta import P
from organizador.ui.tema.tarefas_visual import etiqueta_status
from organizador.ui.tema.tema import C
from organizador.utilitarios.datas import fmt, hoje

DIAS = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]
TAREFAS, SEMANA, DISCIPLINAS = 1, 2, 3  # índices das páginas na janela principal
LARGURA_EMPILHA = 880   # abaixo disso (área de conteúdo) as duas colunas viram uma
LARGURA_ATALHOS = 760   # abaixo disso os botões "Tarefas"/"Minha Semana" do topo somem


class Mini(Cartao):
    clicado = Signal()

    def __init__(self, titulo, cor, simbolo, grande=True):
        super().__init__(titulo, cor, simbolo)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # Espaço/Enter abrem a lista filtrada (CartaoCor.keyPressEvent)
        self.setAccessibleName(f"{titulo}: abrir na aba Tarefas")
        marcar(self.valor, papel="indicador" if grande else "secao")
        self.valor.setWordWrap(True)
        self.sub.setWordWrap(True)  # o texto de apoio quebra linha em vez de alargar o cartão

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit()


class PaginaInicio(QWidget):
    def __init__(self, ctx, navegar):
        super().__init__()
        self.setObjectName("pagina")
        self.ctx, self.nav = ctx, navegar
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        rol = QScrollArea()
        rol.setWidgetResizable(True)
        cont = QWidget()
        cont.setObjectName("pagina")
        rol.setWidget(cont)
        raiz.addWidget(rol)
        v = QVBoxLayout(cont)
        v.setContentsMargins(24, 24, 24, 24)
        v.setSpacing(14)
        self.cab = CabecalhoTela("inicio", "", " ")
        self.saud, self.data = self.cab.titulo, self.cab.sub
        self.atalhos = []
        for txt, pg in (("Tarefas", TAREFAS), ("Minha Semana", SEMANA)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, p=pg: self.nav(p))
            self.cab.adicionar(b)
            self.atalhos.append(b)
        nova = com_icone(QPushButton("Nova tarefa"), "novo", P["sobre_acao"])
        nova.setObjectName("principal")
        nova.setShortcut("Ctrl+N")
        nova.setToolTip("Nova tarefa (Ctrl+N)")
        nova.clicked.connect(self._nova)
        self.cab.adicionar(nova)
        v.addWidget(self.cab)
        defs = (("abertas", "Tarefas abertas", C["azul"], "total", True, "abertas"),
                ("atrasadas", "Atrasadas", C["verm"], "atrasada", True, "atrasadas"),
                ("concluidas", "Concluídas", C["verde"], "concluidas", True, "concluida"),
                ("proximo", "Próximo prazo", C["amar"], "hora", False, "abertas"))
        self.cart, h = {}, QHBoxLayout()
        for k, tit, cor, sim, grande, filtro in defs:
            c = Mini(tit, cor, sim, grande)
            c.clicado.connect(lambda f=filtro: self.nav(TAREFAS, f))
            self.cart[k] = c
            h.addWidget(c)
        v.addLayout(h)
        self.corpo = corpo = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        corpo.setSpacing(14)
        esq, dir_ = QVBoxLayout(), QVBoxLayout()
        esq.setSpacing(14)
        dir_.setSpacing(14)
        ph, _, self.lh = painel("O que preciso fazer hoje?")
        pz, _, self.lz = painel("Próximos prazos")
        pp, _, self.lp = painel("Progresso semanal")
        pd, _, self.ld = painel("Disciplinas")
        for w in (ph, pz):
            esq.addWidget(w)
        esq.addStretch()
        for w in (pp, pd):
            dir_.addWidget(w)
        dir_.addStretch()
        wd = QWidget()
        wd.setLayout(dir_)
        wd.setMinimumWidth(290)
        wd.setMaximumWidth(380)
        self.wd = wd
        we = QWidget()
        we.setLayout(esq)
        corpo.addWidget(we, 3)
        corpo.addWidget(wd, 2)
        v.addLayout(corpo)

    def resizeEvent(self, e):
        """Janela estreita: a coluna da direita desce para baixo da lista e os atalhos do topo somem (estão no menu)."""
        super().resizeEvent(e)
        estreita = self.width() < LARGURA_EMPILHA
        self.corpo.setDirection(QBoxLayout.Direction.TopToBottom if estreita else QBoxLayout.Direction.LeftToRight)
        self.wd.setMaximumWidth(16777215 if estreita else 380)
        for b in self.atalhos:
            b.setVisible(self.width() >= LARGURA_ATALHOS)

    def atualizar(self):
        s, h = self.ctx, hoje()
        d = s.inicio.dados(h)
        agora, dia = datetime.now().hour, date.today()
        self.saud.setText(("Bom dia" if agora < 12 else "Boa tarde" if agora < 18 else "Boa noite")
                          + "! Vamos organizar seu dia.")
        self.data.setText(f"{DIAS[dia.weekday()]}, {dia.day} de {MESES[dia.month - 1]}")
        self.cart["abertas"].definir(d["abertas"], "pendentes e em andamento")
        self.cart["atrasadas"].definir(d["atrasadas"], "prazo vencido" if d["atrasadas"] else "nenhuma atrasada")
        self.cart["concluidas"].definir(d["concluidas_7d"], "últimos 7 dias · ver todas")
        p = d["proximo"]
        if p:
            self.cart["proximo"].definir(p["titulo"], fmt(p["prazo"]) + (f" · {p['hora']}" if p.get("hora") else ""))
        else:
            self.cart["proximo"].definir("Sem prazo futuro", "defina prazos nas tarefas")
        disc = {x["id"]: x for x in s.disciplinas.listar()}
        limpar(self.lh)
        if not d["hoje"]:
            msg(self.lh, "Você não tem tarefas programadas para hoje.")
            self.lh.addWidget(link("+ Nova tarefa", self._nova))
        for t in d["hoje"]:
            self.lh.addWidget(self._linha(t, disc, h))
        if d["hoje_total"] > len(d["hoje"]):
            self.lh.addWidget(link(f"Ver todas ({d['hoje_total']})", lambda: self.nav(TAREFAS, "abertas")))
        limpar(self.lz)
        if not d["prazos"]:
            msg(self.lz, "Nenhum prazo futuro. Defina prazos nas suas tarefas.")
        for t in d["prazos"]:
            linha = QFrame()
            linha.setObjectName("linha")
            hl = QHBoxLayout(linha)
            hl.setContentsMargins(4, 4, 4, 4)
            tit = rotulo(t["titulo"], "corpo", peso="forte")
            tit.setWordWrap(True)
            hl.addWidget(tit, 1)
            if disc.get(t["disciplina_id"]):
                hl.addWidget(etiqueta(disc[t["disciplina_id"]]["nome"], disc[t["disciplina_id"]]["cor"], elidir=True, largura_max=200))
            q = rotulo(f"{fmt(t['prazo'])[:5]} · " + ("amanhã" if t["dias"] == 1 else f"em {t['dias']} dias"), "corpo", "mut")
            hl.addWidget(q)
            self.lz.addWidget(linha)
        if d["prazos"]:
            self.lz.addWidget(link(f"Ver todas ({d['prazos_total']})" if d["prazos_total"] > len(d["prazos"])
                                   else "Ver todas as tarefas", lambda: self.nav(TAREFAS, "abertas")))
        sem = d["semana"]
        limpar(self.lp)
        if not sem["total"]:
            msg(self.lp, "Nenhuma tarefa planejada para esta semana.")
        else:
            lin = QHBoxLayout()
            lin.setSpacing(6)
            lin.addWidget(rotulo(f"{sem['progresso']}%", "indicador"), 0, Qt.AlignmentFlag.AlignBaseline)
            lin.addWidget(rotulo("concluído"), 0, Qt.AlignmentFlag.AlignBaseline)
            lin.addStretch()
            self.lp.addLayout(lin)
            barra = QProgressBar()
            barra.setRange(0, 100)
            barra.setValue(sem["progresso"])
            barra.setTextVisible(False)
            self.lp.addWidget(barra)
            q = rotulo(f"{sem['concluidas']} de {sem['total']} concluídas · {sem['pendentes']} pendentes", "corpo", "mut")
            self.lp.addWidget(q)
        self.lp.addWidget(link("Abrir Minha Semana →", lambda: self.nav(SEMANA)))
        limpar(self.ld)
        ativas = d["disciplinas"]
        if not ativas:
            msg(self.ld, "Nenhuma disciplina cadastrada.")
            self.ld.addWidget(link("Cadastrar disciplina →", lambda: self.nav(DISCIPLINAS)))
        else:
            q = rotulo("1 disciplina ativa" if len(ativas) == 1 else f"{len(ativas)} disciplinas ativas", "corpo", "mut")
            self.ld.addWidget(q)
            cx = QWidget()
            g = QGridLayout(cx)
            g.setContentsMargins(0, 0, 0, 0)
            for i, x in enumerate(ativas[:6]):
                g.addWidget(etiqueta(x["nome"], x["cor"], elidir=True), i // 2, i % 2, Qt.AlignmentFlag.AlignLeft)
            g.setColumnStretch(0, 1)
            g.setColumnStretch(1, 1)
            self.ld.addWidget(cx)
            if len(ativas) > 6:
                mais = rotulo(f"+ {len(ativas) - 6} outras", "corpo", "mut")
                self.ld.addWidget(mais)
            self.ld.addWidget(link("Ver disciplinas →", lambda: self.nav(DISCIPLINAS)))

    def _linha(self, t, disc, h):
        w = QFrame()
        w.setObjectName("linha")
        l = QHBoxLayout(w)
        l.setContentsMargins(4, 4, 4, 4)
        tb = link(t["titulo"], lambda i=t["id"]: self._editar(i))
        tb.setToolTip("Ver detalhes / editar")
        l.addWidget(tb, 1)
        x = disc.get(t["disciplina_id"])
        if x:
            l.addWidget(etiqueta(x["nome"], x["cor"], elidir=True, largura_max=200))
        if t.get("hora"):
            hr, _ = icone_texto("hora", t["hora"], C["mut"], 14)
            l.addWidget(hr)
        l.addWidget(etiqueta(NOME_PRIO[t["prioridade"]], COR_PRIO[t["prioridade"]]))
        est = etiqueta_status(t, h)  # mesma regra dos cartões de Tarefas: "a fazer" no prazo não leva etiqueta
        if est:
            l.addWidget(etiqueta(est[0], est[1]))
        return w

    def _editar(self, i):
        d = DialogoTarefa(self.ctx, self.ctx.tarefas.r.obter(i))
        if d.exec():
            self.ctx.tarefas.editar(i, **d.dados())
            self.atualizar()

    @Slot()

    def _nova(self):
        d = DialogoTarefa(self.ctx)
        if d.exec():
            self.ctx.tarefas.criar(**d.dados())
            self.atualizar()
