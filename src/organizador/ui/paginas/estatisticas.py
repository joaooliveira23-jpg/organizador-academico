"""Aba Estatísticas: Visão geral -> Detalhe da disciplina -> Histórico de estudos.

A página guarda o ESTADO de cada vista (período, filtros, modo do gráfico) e uma pilha de navegação: ao voltar do detalhe
ou do histórico, a vista de origem reaparece exatamente como estava. Os números vêm prontos do EstatisticasServico; a
página só decide o que pedir e quando. A atualização segue o fluxo de eventos do app (sessões, tarefas, cadastros):
a janela chama `atualizar()` quando a aba está visível e mudou algo, ou quando o usuário volta para ela.
"""
from dataclasses import dataclass, replace

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import QHBoxLayout, QInputDialog, QMessageBox, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from organizador.servicos import estatisticas_servico as E
from organizador.servicos.foco_servico import SEM_DISCIPLINA
from organizador.ui.componentes.base import CabecalhoTela, marcar
from organizador.ui.componentes.dialogo_estudo_manual import DialogoEstudoManual
from organizador.ui.componentes.icones import com_icone
from organizador.ui.paginas.estatisticas_vistas import VistaDetalhe, VistaGeral, VistaHistorico
from organizador.ui.tema import disciplinas_visual as DV
from organizador.ui.tema import estatisticas_visual as V
from organizador.ui.tema.paleta import P

GERAL, DETALHE, HISTORICO = 0, 1, 2
PAGINA_HISTORICO = 100  # registros por página da lista (não afeta os totais)
SUB = {GERAL: V.SUB["geral"], DETALHE: V.SUB["detalhe"], HISTORICO: V.SUB["historico"]}


@dataclass
class Estado:
    vista: int = GERAL
    periodo: E.Periodo = None          # visão geral e histórico
    origem: str = None                 # None = todas
    disciplina: int = None             # detalhe (obrigatório) e histórico (None = todas)
    ref: E.Periodo = None              # detalhe: período de comparação (None = sugestão automática)
    modo: str = "total"                # detalhe: "total" | "ritmo"


class PaginaEstatisticas(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.e = ctx.estatisticas
        hoje = lambda: self.ctx.estatisticas.hoje()  # noqa: E731  (o contexto pode ser recriado após restaurar backup)
        self.est = Estado(periodo=E.semana(hoje()))
        self.voltas = []  # pilha de estados anteriores (Voltar)
        self.lim_hist = PAGINA_HISTORICO
        v = QVBoxLayout(self)
        v.setContentsMargins(*V.MARGENS_PAGINA)  # as mesmas margens da aba Tarefas
        v.setSpacing(V.ESPACO_PAGINA)
        # trilha de volta (volta para "Estatísticas" ou para a disciplina): aparece no detalhe e no histórico
        self.b_voltar = QPushButton("Estatísticas")
        marcar(self.b_voltar, variante="secundario")
        com_icone(self.b_voltar, "voltar", P["tx"], 14)
        self.b_voltar.setFixedHeight(30)
        self.b_voltar.setShortcut("Alt+Left")
        trilha = QHBoxLayout()
        trilha.addWidget(self.b_voltar)
        trilha.addStretch(1)
        v.addLayout(trilha)
        self.cab = CabecalhoTela("estatisticas", "Estatísticas", SUB[GERAL])
        self.b_registrar = QPushButton("Registrar estudo")
        self.b_registrar.setObjectName("principal")  # mesmo botão principal das outras abas
        com_icone(self.b_registrar, "novo", P["sobre_acao"], 15)
        self.b_registrar.setMinimumHeight(V.ALTURA_ACAO)
        self.b_registrar.setShortcut("Ctrl+N")
        self.b_registrar.setToolTip("Registrar um estudo feito fora do cronômetro (Ctrl+N)")
        self.cab.adicionar(self.b_registrar)
        v.addWidget(self.cab)
        self.pilha = QStackedWidget()
        self.geral, self.detalhe, self.hist = VistaGeral(hoje), VistaDetalhe(hoje), VistaHistorico(hoje)
        for w in (self.geral, self.detalhe, self.hist):
            sa = QScrollArea()
            sa.setWidgetResizable(True)
            sa.setFrameShape(QScrollArea.Shape.NoFrame)
            sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            sa.setWidget(w)
            self.pilha.addWidget(sa)
        v.addWidget(self.pilha, 1)
        # visão geral
        self.geral.periodo_mudou.connect(lambda p: self._mudar(periodo=p))
        self.geral.abrir_disciplina.connect(self.abrir_detalhe)
        self.geral.abrir_dias.connect(self.abrir_dias)
        self.geral.abrir_historico.connect(lambda: self._ir(replace(self.est, vista=HISTORICO, disciplina=None, origem=None)))
        self.geral.definir_meta.connect(self._meta)
        # detalhe
        self.detalhe.atual_mudou.connect(lambda p: self._mudar(periodo=p, ref=None))
        self.detalhe.ref_mudou.connect(lambda p: self._mudar(ref=p))
        self.detalhe.modo_mudou.connect(lambda m: self._mudar(modo=m))
        # histórico
        self.hist.periodo_mudou.connect(lambda p: self._mudar(periodo=p))
        self.hist.disciplina_mudou.connect(lambda d: self._mudar(disciplina=d))
        self.hist.origem_mudou.connect(lambda o: self._mudar(origem=o))
        self.hist.carregar_mais.connect(self._mais)
        self.hist.editar.connect(self.corrigir)
        self.b_voltar.clicked.connect(self.voltar)
        self.b_registrar.clicked.connect(self.registrar)

    # ---------- navegação ----------
    def _ir(self, novo: Estado):
        """Abre outra vista guardando a atual (com período, filtros e modo) para o Voltar."""
        self.voltas.append(self.est)
        self.est = novo
        self.lim_hist = PAGINA_HISTORICO
        self.atualizar()

    @Slot(int)
    def abrir_detalhe(self, disciplina_id):
        self._ir(replace(self.est, vista=DETALHE, disciplina=disciplina_id, ref=None, origem=None))

    def abrir_dias(self, ini, fim):
        """Registros do dia clicado (todas as disciplinas, como o gráfico da visão geral)."""
        self._ir(replace(self.est, vista=HISTORICO, periodo=E.intervalo(ini, fim), disciplina=None, origem=None))

    @Slot()
    def voltar(self):
        if self.voltas:
            self.est = self.voltas.pop()
            self.lim_hist = PAGINA_HISTORICO
            self.atualizar()

    def _mudar(self, **mud):
        self.est = replace(self.est, **mud)
        self.lim_hist = PAGINA_HISTORICO
        self.atualizar()

    @Slot()
    def _mais(self):
        self.lim_hist += PAGINA_HISTORICO
        self.atualizar()

    # ---------- exibição ----------
    def _nome_disciplina(self, did):
        if did is None:
            return None
        if did == SEM_DISCIPLINA:
            return "Sem disciplina"
        d = self.ctx.disciplinas.obter(did)
        return d["nome"] if d else "Disciplina"

    def atualizar(self):
        """Recalcula a vista atual com o estado guardado (nunca volta filtros ao padrão)."""
        self.e = self.ctx.estatisticas
        s = self.est
        self.pilha.setCurrentIndex(s.vista)
        # trilha: nome da vista para onde o Voltar leva
        if self.voltas:
            ant = self.voltas[-1]
            self.b_voltar.setText(self._nome_disciplina(ant.disciplina) if ant.vista == DETALHE else "Estatísticas")
            self.b_voltar.setToolTip(f"Voltar para {self.b_voltar.text()} (Alt + seta para a esquerda)")
            self.b_voltar.setAccessibleName(f"Voltar para {self.b_voltar.text()}")
        self.b_voltar.setVisible(bool(self.voltas))
        self.cab.sub.setText(SUB[s.vista])
        disciplinas = self.ctx.disciplinas.listar()
        if s.vista == GERAL:
            self.cab.icone.definir("estatisticas", P["acao"])
            self.cab.titulo.setText("Estatísticas")
            self.geral.mostrar(self.e.visao_geral(s.periodo))
        elif s.vista == DETALHE:
            d = self.e.detalhe(s.disciplina, s.periodo, s.ref)
            disc = d["disciplina"]
            self.cab.icone.definir(DV.icone(disc.get("icone")) if disc["id"] != SEM_DISCIPLINA else "categoria",
                                   disc["cor"] or P["acao"])
            self.cab.titulo.setText(disc["nome"])
            self.cab.sub.setText(SUB[DETALHE] + (" · arquivada" if disc["arquivada"] else "")
                                 + (f" · {disc['codigo']}" if disc.get("codigo") else ""))
            self.detalhe.mostrar(d, s.modo)
        else:
            self.cab.icone.definir("historico", P["acao"])
            self.cab.titulo.setText("Histórico de estudos")
            self.hist.opcoes(disciplinas, self.e.origens_presentes())
            h = self.e.historico(s.periodo, s.disciplina, s.origem, limite=self.lim_hist)
            self.hist.mostrar(h, s.periodo, s.disciplina, s.origem)

    # ---------- ações ----------
    def _alvo_padrao(self):
        """No detalhe (e no histórico filtrado), o registro já vem com a disciplina, se ela aceita novos registros."""
        did = self.est.disciplina if self.est.vista in (DETALHE, HISTORICO) else None
        if did and did != SEM_DISCIPLINA:
            d = self.ctx.disciplinas.obter(did)
            if d and not d["arquivada"]:
                return ("disciplina", did)
        return None

    @Slot()
    def registrar(self):
        dlg = DialogoEstudoManual(self.ctx, self._alvo_padrao(), self)
        if dlg.alvo_vazio:
            QMessageBox.information(self, "Registrar estudo", "Cadastre uma disciplina ou tarefa antes de registrar estudos.")
            return
        if dlg.exec():
            self.atualizar()  # o evento da sessão também chega; a janela vê a versão e não recarrega de novo

    @Slot(int)
    def corrigir(self, sessao_id):
        s = self.ctx.foco.obter_sessao(sessao_id)
        if not s or s["origem"] != "manual":
            return
        if DialogoEstudoManual(self.ctx, parent=self, sessao=s).exec():
            self.atualizar()

    @Slot()
    def _meta(self):
        atual = self.e.meta_semanal_h()
        h, ok = QInputDialog.getDouble(self, "Meta semanal", "Horas de estudo por semana (0 desliga a meta):", atual, 0, 168, 1)
        if ok:
            self.e.definir_meta_semanal(h)
            self.atualizar()
