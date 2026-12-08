"""As três vistas da aba Estatísticas (layout das ilustrações aprovadas): Visão geral, Detalhe da disciplina e
Histórico de estudos.

Cada vista só monta widgets e exibe os dados PRONTOS que recebe em `mostrar(...)` (vindos do EstatisticasServico);
pedidos do usuário saem como sinais e a página decide o que consultar. Nenhum SQL aqui.
"""
from datetime import timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from organizador.servicos import estatisticas_servico as E
from organizador.servicos.foco_servico import SEM_DISCIPLINA
from organizador.ui.componentes.base import CartaoCor, QuadroIcone, marcar, texto
from organizador.ui.componentes.fluxo import FlowLayout
from organizador.ui.componentes.graficos_estatisticas import GraficoComparacao, GraficoDias, LinhaBarra
from organizador.ui.componentes.icones import RotuloIcone, com_icone
from organizador.ui.componentes.seletor_periodo import ComboPeriodo, ComboTipo, NavPeriodo
from organizador.ui.tema import disciplinas_visual as DV
from organizador.ui.tema import estatisticas_visual as V
from organizador.ui.tema.paleta import P



# ---------------------------------------------------------------- peças comuns
def painel(margem=18, espaco=10):
    f = QFrame()
    f.setProperty("sup", "painel")
    v = QVBoxLayout(f)
    v.setContentsMargins(margem, margem - 4, margem, margem - 4)
    v.setSpacing(espaco)
    return f, v


def combo(nome, itens, largura=190):
    c = QComboBox()
    c.setAccessibleName(nome)
    c.setToolTip(nome)
    c.setMinimumHeight(V.ALTURA_CONTROLE)
    c.setMinimumWidth(largura)
    for rot, dado in itens:
        c.addItem(rot, dado)
    return c


def separador_v():
    s = QFrame()
    s.setObjectName("sepV")
    s.setFixedSize(1, 28)
    return s


def selecionar_dado(c, dado):
    i = c.findData(dado)
    if i >= 0 and i != c.currentIndex():
        c.blockSignals(True)
        c.setCurrentIndex(i)
        c.blockSignals(False)


def limpar(lay):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().hide()  # some já; a exclusão de fato acontece no próximo ciclo de eventos
            it.widget().deleteLater()
        elif it.layout():
            limpar(it.layout())


def opcoes_disciplinas(c, disciplinas, todas="Todas as disciplinas"):
    """Preenche um combo de disciplinas (inclusive arquivadas, para consultar o histórico) + 'Sem disciplina'."""
    atual = c.currentData()
    c.blockSignals(True)
    c.clear()
    c.addItem(todas, None)
    for d in disciplinas:
        c.addItem(d["nome"] + (" (arquivada)" if d["arquivada"] else ""), d["id"])
    c.addItem("Sem disciplina", SEM_DISCIPLINA)
    c.blockSignals(False)
    selecionar_dado(c, atual)


def relacao_onde(onde):
    """'na semana anterior' -> 'à semana anterior'; 'no mês anterior' -> 'ao mês anterior'."""
    return {"na ": "à ", "no ": "ao "}.get(onde[:3], "a ") + onde[3:]


def relacao(r):
    """'Semana anterior' -> 'à semana anterior'; 'Mês anterior' -> 'ao mês anterior'; 'Setembro' -> 'a setembro'."""
    if r.startswith("Semana"):
        return "à " + r[0].lower() + r[1:]
    if r.startswith("Mês"):
        return "ao " + r[0].lower() + r[1:]
    return "a " + E.no_texto(r)


def distribuir(grade, cartoes, largura, minimo=250):
    """Cartões lado a lado enquanto couberem (mínimo `minimo` px cada); senão quebram em linhas. Mantém a janela
    mínima do app sem rolagem horizontal."""
    cols = V.colunas(largura, minimo, len(cartoes))
    for c in cartoes:
        grade.removeWidget(c)
    for i in range(4):
        grade.setColumnStretch(i, 1 if i < cols else 0)
    for i, c in enumerate(cartoes):
        ultimo_sozinho = i == len(cartoes) - 1 and len(cartoes) % cols and cols > 1
        grade.addWidget(c, i // cols, i % cols, 1, cols - (i % cols) if ultimo_sozinho else 1)


class Indicador(QFrame):
    """Cartão de número (ícone, título, valor e uma linha de apoio), como nas ilustrações."""

    def __init__(self, icone, titulo, cor=P["acao"], tom_valor="acao"):
        super().__init__()
        self.setProperty("sup", "painel")
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 12, 16, 12)
        h.setSpacing(14)
        self.quadro = QuadroIcone(icone, cor, 42)
        h.addWidget(self.quadro, 0, Qt.AlignmentFlag.AlignTop)
        v = QVBoxLayout()
        v.setSpacing(1)
        self.titulo = texto(titulo, "compacto", tom="mut")
        self.valor = texto("", "indicador", tom=tom_valor)
        self.sub = texto("", "apoio", tom="mut", quebra=True)
        v.addWidget(self.titulo)
        v.addWidget(self.valor)
        v.addWidget(self.sub)
        self.extra = QVBoxLayout()
        self.extra.setSpacing(4)
        v.addLayout(self.extra)
        v.addStretch(1)  # conteúdo alinhado pelo topo: título e valor na mesma altura em todos os cartões
        h.addLayout(v, 1)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)


class LinhaRegistro(QWidget):
    """Um registro de estudo em lista curta: data/hora | disciplina (e a atividade, menor) | origem | duração."""

    def __init__(self, x):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(4, 6, 4, 6)
        h.setSpacing(12)
        q = texto(quando_registro(x), "apoio", tom="mut")
        q.setFixedWidth(92)
        h.addWidget(q)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(texto(x["disciplina"] + (" (arquivada)" if x["arquivada"] else ""), "compacto", peso="forte", elidir=True))
        col.addWidget(texto(E.atividade(x), "apoio", tom="mut", elidir=True))
        h.addLayout(col, 1)
        orig = texto(x["origem_nome"], "compacto", elidir=True)
        orig.setFixedWidth(118)
        h.addWidget(orig)
        dur = texto(E.fmt_duracao(x["tempo_s"]), "compacto", peso="forte")
        dur.setFixedWidth(76)
        dur.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(dur)
        self.setAccessibleName(f"{quando_registro(x)}: {x['disciplina']}, {E.atividade(x)}, {x['origem_nome']}, "
                               f"{E.fmt_duracao(x['tempo_s'])}")


def quando_registro(x):
    d = f"{x['data'][8:10]}/{x['data'][5:7]}"
    h = E.hora_registro(x)
    return d if h == "—" else f"{d} · {h}"


def preencher_registros(lay, itens, vazio=V.VAZIO["periodo"]):
    limpar(lay)
    for i, x in enumerate(itens):
        if i:
            sep = QFrame()
            sep.setObjectName("sepH")
            sep.setFixedHeight(1)
            lay.addWidget(sep)
        lay.addWidget(LinhaRegistro(x))
    if not itens:
        lay.addWidget(texto(vazio, "apoio", tom="mut"))


def preencher_diferenca(card, c, rotulo_ref, extra=""):
    """Cartão no padrão 'Diferença': ícone e cor pela direção, '+1h 20min', percentual e a referência."""
    dif, tend = c["diferenca_s"], c["tendencia"]
    card.quadro.definir(tend, V.COR_TENDENCIA[tend])
    marcar(card.valor, tom=V.TOM_TENDENCIA[tend])
    ref_txt = "sem registros" if c["ref_total_s"] == 0 else E.fmt_duracao(c["ref_total_s"])
    if tend == "estavel":
        card.valor.setText("Estável")
        card.sub.setText(f"Mesmo tempo que {rotulo_ref} ({ref_txt}){extra}")
    else:
        card.valor.setText(("+" if dif > 0 else "−") + E.fmt_diferenca(dif))
        pct = f" de {abs(c['diferenca_pct']):.0f}%" if c.get("diferenca_pct") is not None else ""
        card.sub.setText(f"{'Aumento' if dif > 0 else 'Redução'}{pct} em relação {rotulo_ref} ({ref_txt}){extra}")
    card.setAccessibleName(f"{card.titulo.text()}: {card.valor.text()}. {card.sub.text()}")


# ====================================================================== visão geral
class VistaGeral(QWidget):
    periodo_mudou = Signal(object)
    abrir_disciplina = Signal(int)
    abrir_dias = Signal(object, object)
    abrir_historico = Signal()
    definir_meta = Signal()

    def __init__(self, hoje_fn):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        barra = QWidget()
        fl = FlowLayout(barra, 12, 8)
        self.nav = NavPeriodo(hoje_fn, "Período")
        self.tipo = ComboTipo(hoje_fn)
        fl.addWidget(self.nav)
        fl.addWidget(separador_v())
        fl.addWidget(self.tipo)
        v.addWidget(barra)
        linha = QFrame()
        linha.setObjectName("sepH")
        linha.setFixedHeight(1)
        v.addWidget(linha)
        # números
        self.kp = QGridLayout()
        self.kp.setSpacing(12)
        self.k_tempo = Indicador("hora", "Tempo estudado")
        self.k_meta = Indicador("meta", "Meta semanal", tom_valor=None)
        self.meta_barra = QProgressBar()
        self.meta_barra.setTextVisible(False)
        self.meta_barra.setFixedHeight(8)
        self.meta_barra.setObjectName("metaBarra")
        self.meta_pct = texto("", "apoio", tom="mut")
        # a linha da barra fica num widget: escondido, ele sai do layout (um layout vazio limitaria a largura do cartão
        # e o Qt centralizaria o conteúdo, desalinhando "Meta semanal" dos outros cartões)
        self.meta_linha = QWidget()
        lm = QHBoxLayout(self.meta_linha)
        lm.setContentsMargins(0, 0, 0, 0)
        lm.setSpacing(10)
        lm.addWidget(self.meta_barra, 1)
        lm.addWidget(self.meta_pct)
        self.k_meta.extra.addWidget(self.meta_linha)
        self.b_meta = QPushButton("Definir meta")
        marcar(self.b_meta, variante="linkSutil", colado=True)  # alinhado à esquerda com o texto do cartão
        self.b_meta.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_meta.setToolTip("Meta opcional de horas por semana (independente da meta de sessões do Foco)")
        self.k_meta.extra.addWidget(self.b_meta, 0, Qt.AlignmentFlag.AlignLeft)
        self.k_prod = Indicador("aumento", "Produtividade", P["ok"], tom_valor="ok")
        self.k_prod.setToolTip("Tempo total de estudo de todas as disciplinas comparado com o período anterior "
                               "(com o período em andamento, os mesmos dias decorridos nos dois).")
        self.kp.addWidget(self.k_tempo, 0, 0)
        self.kp.addWidget(self.k_meta, 0, 1)
        self.kp.addWidget(self.k_prod, 0, 2)
        v.addLayout(self.kp)
        # gráficos
        self.c_dias, vd = painel()
        vd.addWidget(texto("Tempo por dia", "secao"))
        self.g_dias = GraficoDias()
        vd.addWidget(self.g_dias, 1)
        self.c_disc, self.v_disc_lay = painel(espaco=4)
        self.v_disc_lay.addWidget(texto("Por disciplina", "secao"))
        self.lista_disc = QVBoxLayout()
        self.lista_disc.setSpacing(4)
        self.v_disc_lay.addLayout(self.lista_disc)
        self.v_disc_lay.addStretch(1)
        self.grade = QGridLayout()
        self.grade.setSpacing(14)
        v.addLayout(self.grade)
        self._colunas = None
        # últimos registros de estudo (na própria aba)
        self.c_reg, vr = painel(espaco=4)
        cab = QHBoxLayout()
        cab.setSpacing(12)
        cab.addWidget(RotuloIcone("historico", P["tx2"], 20))
        tit = QVBoxLayout()
        tit.setSpacing(0)
        self.reg_titulo = texto("Últimos registros de estudo", "secao")
        tit.addWidget(self.reg_titulo)
        self.medidas = texto("", "apoio", tom="mut", elidir=True)
        self.medidas.setToolTip("Medidas diferentes: registros são as entradas de tempo; sessões Pomodoro concluídas são "
                                "pomodoros que chegaram ao fim.")
        tit.addWidget(self.medidas)
        cab.addLayout(tit, 1)
        self.b_hist = QPushButton("Ver histórico")
        marcar(self.b_hist, variante="linkSutil")
        self.b_hist.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_hist.setToolTip("Todos os registros do período, com filtros e correção de registros manuais")
        cab.addWidget(self.b_hist, 0, Qt.AlignmentFlag.AlignTop)
        vr.addLayout(cab)
        self.lista_reg = QVBoxLayout()
        self.lista_reg.setSpacing(0)
        vr.addLayout(self.lista_reg)
        v.addWidget(self.c_reg)
        v.addStretch(1)
        self.nav.mudou.connect(self.periodo_mudou)
        self.tipo.mudou.connect(self.periodo_mudou)
        self.g_dias.ativado.connect(self._dia)
        self.b_hist.clicked.connect(self.abrir_historico)
        self.b_meta.clicked.connect(self.definir_meta)
        self._dados = None
        self._arrumar(True)

    def _arrumar(self, forcar=False):
        duas = self.width() >= V.GRAFICOS_LADO_A_LADO
        if duas == self._colunas and not forcar:
            return
        self._colunas = duas
        for w in (self.c_dias, self.c_disc):
            self.grade.removeWidget(w)
        self.grade.addWidget(self.c_dias, 0, 0)
        self.grade.addWidget(self.c_disc, 0, 1) if duas else self.grade.addWidget(self.c_disc, 1, 0)
        self.grade.setColumnStretch(0, 3)
        self.grade.setColumnStretch(1, 2 if duas else 0)

    def _cartoes(self):
        semana = self._dados is not None and self._dados["periodo"].tipo == "semana"
        distribuir(self.kp, [self.k_tempo] + ([self.k_meta] if semana else []) + [self.k_prod], self.width(), V.CARTAO_MIN)
        if not semana:
            self.kp.removeWidget(self.k_meta)

    def resizeEvent(self, e):
        self._arrumar()
        self._cartoes()
        super().resizeEvent(e)

    def _dia(self, i):
        x = self._dados["serie"][i]
        self.abrir_dias.emit(x["ini"], x["fim"])

    def mostrar(self, v):
        self._dados = v
        self.nav.definir(v["periodo"])
        self.tipo.definir(v["periodo"])
        andamento = " (até hoje)" if v["em_andamento"] else ""
        if v["futuro"]:
            self.k_tempo.valor.setText("—")
            self.k_tempo.sub.setText(V.VAZIO["futuro"])
            self.k_prod.valor.setText("—")
            self.k_prod.sub.setText("O período ainda não começou.")
        else:
            self.k_tempo.valor.setText(E.fmt_duracao(v["total_s"]))
            self.k_tempo.sub.setText(f"Média de {E.fmt_duracao(v['media_dia_s'])} por dia{andamento}" if v["total_s"]
                                     else "Nenhum estudo registrado neste período.")
            pr = v["produtividade"]
            extra = " · mesmos dias" if pr["corte"] else ""
            preencher_diferenca(self.k_prod, pr, relacao_onde(pr["onde_ref"]), extra)
        # meta semanal: só na semana; discreta quando não definida
        semana = v["periodo"].tipo == "semana"
        self.k_meta.setVisible(semana)
        meta = v["meta_semanal_s"]
        self.meta_linha.setVisible(bool(meta))
        if meta:
            pct = min(100, round(100 * v["total_s"] / meta))
            self.k_meta.valor.setTextFormat(Qt.TextFormat.RichText)
            self.k_meta.valor.setText(f"<b>{E.fmt_duracao(v['total_s'])}</b> <span style='font-weight:400'>de {E.fmt_duracao(meta)}</span>")
            self.k_meta.valor.setAccessibleName(f"{E.fmt_duracao(v['total_s'])} de {E.fmt_duracao(meta)}")
            self.k_meta.sub.setVisible(False)
            self.meta_barra.setRange(0, meta)
            self.meta_barra.setValue(min(meta, v["total_s"]))
            self.meta_pct.setText(f"{pct}%")
            self.meta_barra.setAccessibleName(f"Meta semanal: {pct}%")
            self.b_meta.setText("Alterar meta")
        else:
            self.k_meta.valor.setTextFormat(Qt.TextFormat.PlainText)
            self.k_meta.valor.setText("Sem meta")
            self.k_meta.sub.setVisible(False)  # só título, "Sem meta" e "Definir meta"
            self.b_meta.setText("Definir meta")
        self._cartoes()
        # gráficos
        self.g_dias.definir(v["serie"], v["hoje"])
        limpar(self.lista_disc)
        maximo = max([g["tempo_s"] for g in v["por_disciplina"]] + [0])
        for g in v["por_disciplina"]:
            ln = LinhaBarra(g["nome"], g["tempo_s"], g["pct"], maximo, " (arquivada)" if g["arquivada"] else "", cor=g["cor"])
            ln.clicado.connect(lambda did=g["disciplina_id"]: self.abrir_disciplina.emit(did))
            self.lista_disc.addWidget(ln)
        if not v["por_disciplina"]:
            self.lista_disc.addWidget(texto(V.VAZIO["futuro"] if v["futuro"] else
                                            V.VAZIO["disciplinas"],
                                            "apoio", tom="mut", quebra=True))
        # últimos registros
        self.reg_titulo.setText("Últimos registros de estudo")
        self.medidas.setText(f"{v['registros']} {'registro' if v['registros'] == 1 else 'registros'} no período · "
                             f"{v['pomodoros']} {'sessão Pomodoro concluída' if v['pomodoros'] == 1 else 'sessões Pomodoro concluídas'}")
        preencher_registros(self.lista_reg, v["recentes"],
                            vazio=V.VAZIO["futuro"] if v["futuro"] else V.VAZIO["periodo"])


# ====================================================================== detalhe da disciplina
class GrupoAtividade(QWidget):
    """Uma atividade (categoria, Estudo direto, Sem categoria, Tarefas excluídas): duração e participação; abre para
    mostrar as tarefas vinculadas."""

    def __init__(self, g):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        expansivel = bool(g["itens"])
        self.cab = cab = CartaoCor(fundo=P["cartao"], borda=P["borda"], raio=10, realce=P["acao"], focavel=expansivel)
        cab.setFixedHeight(44)
        h = QHBoxLayout(cab)
        h.setContentsMargins(10, 4, 12, 4)
        h.setSpacing(10)
        self.seta = RotuloIcone("avancar", P["tx2"], 14)
        self.seta.setFixedWidth(14)
        self.seta.setVisible(expansivel)
        h.addWidget(self.seta)
        if not expansivel:
            h.addSpacing(14)
        cor = g["cor"] or {"direto": P["acao"], "excluidas": P["tx3"]}.get(g["tipo"], P["tx2"])
        ic = {"direto": DV.icone("livro"), "excluidas": "lixeira"}.get(g["tipo"], "categoria")
        h.addWidget(QuadroIcone(ic, cor, 26))
        h.addWidget(texto(g["nome"], "compacto", peso="forte", elidir=True), 1)
        n = len(g["itens"])
        if n:
            h.addWidget(texto(f"{n} {'tarefa' if n == 1 else 'tarefas'}", "apoio", tom="mut"))
        h.addWidget(texto(E.fmt_duracao(g["tempo_s"]), "compacto", peso="forte"))
        pct = texto(f"{g['pct']:.0f}%", "apoio", tom="mut")
        pct.setMinimumWidth(38)
        pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(pct)
        acc = f"{g['nome']}: {E.fmt_duracao(g['tempo_s'])}, {g['pct']:.0f}% do tempo"
        cab.setAccessibleName(acc + (f", {n} tarefas. Enter mostra as tarefas" if expansivel else ""))
        cab.setToolTip(acc)
        v.addWidget(cab)
        self.corpo = QWidget()
        vc = QVBoxLayout(self.corpo)
        vc.setContentsMargins(60, 2, 12, 6)
        vc.setSpacing(2)
        for it in g["itens"]:
            hl = QHBoxLayout()
            hl.setSpacing(10)
            hl.addWidget(texto(it["titulo"] + (" (excluída)" if it["excluida"] else ""), "apoio",
                               tom="mut" if it["excluida"] else None, elidir=True), 1)
            hl.addWidget(texto(E.fmt_duracao(it["tempo_s"]), "apoio"))
            p = texto(f"{it['pct']:.0f}%", "apoio", tom="mut")
            p.setMinimumWidth(38)
            p.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            hl.addWidget(p)
            vc.addLayout(hl)
        self.corpo.setVisible(False)
        v.addWidget(self.corpo)
        if expansivel:
            cab.setCursor(Qt.CursorShape.PointingHandCursor)
            cab.mousePressEvent = self._alternar

    def _alternar(self, e=None):
        if e is not None and e.button() != Qt.MouseButton.LeftButton:
            return
        aberto = not self.corpo.isVisible()
        self.corpo.setVisible(aberto)
        self.seta.definir("expandir" if aberto else "avancar", P["tx2"])
        self.cab.setAccessibleDescription("aberto" if aberto else "fechado")


class Secao(QFrame):
    """Painel recolhível ("Tempo por atividade", com seta): o cabeçalho abre e fecha o conteúdo (Enter/Espaço também)."""

    def __init__(self, titulo, aberto=False):
        super().__init__()
        self.setProperty("sup", "painel")
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(6)
        self.cab = cab = CartaoCor(raio=10, focavel=True, realce=P["acao"])
        cab.setFixedHeight(46)
        cab.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(cab)
        h.setContentsMargins(16, 4, 16, 4)
        h.addWidget(texto(titulo, "secao"))
        h.addStretch(1)
        self.sub = texto("", "apoio", tom="mut", elidir=True)
        h.addWidget(self.sub)
        self.seta = RotuloIcone("avancar", P["tx"], 16)
        h.addWidget(self.seta)
        cab.setAccessibleName(titulo)
        v.addWidget(cab)
        self.corpo = QWidget()
        self.v = QVBoxLayout(self.corpo)
        self.v.setContentsMargins(14, 0, 14, 12)
        self.v.setSpacing(6)
        v.addWidget(self.corpo)
        cab.mousePressEvent = self._alternar
        self.definir_aberto(aberto)

    def definir_aberto(self, aberto):
        self.aberto = aberto
        self.corpo.setVisible(aberto)
        self.seta.definir("expandir" if aberto else "avancar", P["tx"])
        self.cab.setAccessibleDescription("aberto" if aberto else "fechado. Enter abre")

    def _alternar(self, e=None):
        if e is None or e.button() == Qt.MouseButton.LeftButton:
            self.definir_aberto(not self.aberto)


class VistaDetalhe(QWidget):
    atual_mudou = Signal(object)
    ref_mudou = Signal(object)
    modo_mudou = Signal(str)

    def __init__(self, hoje_fn):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        # seletores: Período atual | Comparar com | tipo
        sel = QWidget()
        fl = FlowLayout(sel, 14, 8)
        self.sel_a = ComboPeriodo(hoje_fn, "Período atual")
        self.sel_r = ComboPeriodo(hoje_fn, "Comparar com")
        self.tipo = ComboTipo(hoje_fn)
        for rot, w in (("Período atual", self.sel_a), ("Comparar com", self.sel_r), ("", self.tipo)):
            caixa = QWidget()
            vb = QVBoxLayout(caixa)
            vb.setContentsMargins(0, 0, 0, 0)
            vb.setSpacing(4)
            vb.addWidget(texto(rot or " ", "compacto", tom="mut"))
            vb.addWidget(w)
            if rot != "Período atual":
                fl.addWidget(separador_v())
            fl.addWidget(caixa)
        v.addWidget(sel)
        # números
        kp = QGridLayout()
        kp.setSpacing(12)
        self.k_tempo = Indicador("hora", "Tempo estudado")
        self.k_dif = Indicador("aumento", "Diferença", P["ok"], tom_valor="ok")
        self.kp = kp
        v.addLayout(kp)
        # gráfico
        cg, vg = painel(espaco=8)
        topo = QHBoxLayout()
        tit = QVBoxLayout()
        tit.setSpacing(0)
        self.g_titulo = texto("", "secao")
        self.g_sub = texto("", "apoio", tom="mut")
        tit.addWidget(self.g_titulo)
        tit.addWidget(self.g_sub)
        topo.addLayout(tit, 1)
        seg = QFrame()
        seg.setObjectName("segmentado")
        hs = QHBoxLayout(seg)
        hs.setContentsMargins(3, 3, 3, 3)
        hs.setSpacing(2)
        self.grupo_modo = QButtonGroup(self)
        self.b_total, self.b_ritmo = QPushButton("Total por período"), QPushButton("Ritmo acumulado")
        for b, k in ((self.b_total, "total"), (self.b_ritmo, "ritmo")):
            b.setCheckable(True)
            b.setMinimumHeight(32)
            marcar(b, variante="segmento")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.grupo_modo.addButton(b)
            hs.addWidget(b)
            b.clicked.connect(lambda _=False, k=k: self.modo_mudou.emit(k))
        topo.addWidget(seg, 0, Qt.AlignmentFlag.AlignTop)
        vg.addLayout(topo)
        self.grafico = GraficoComparacao()
        vg.addWidget(self.grafico)
        self.frases = texto("", "apoio", tom="mut", quebra=True)
        self.frases.setTextFormat(Qt.TextFormat.PlainText)
        vg.addWidget(self.frases)
        v.addWidget(cg)
        # atividades (recolhível) e histórico
        self.sec_ativ = Secao("Tempo por atividade", aberto=True)
        self.grupos = QVBoxLayout()
        self.grupos.setSpacing(6)
        self.sec_ativ.v.addLayout(self.grupos)
        v.addWidget(self.sec_ativ)
        v.addStretch(1)
        self.sel_a.mudou.connect(self.atual_mudou)
        self.sel_r.mudou.connect(self.ref_mudou)
        self.tipo.mudou.connect(self.atual_mudou)

    def resizeEvent(self, e):
        distribuir(self.kp, [self.k_tempo, self.k_dif], self.width(), V.CARTAO_MIN_DETALHE)
        super().resizeEvent(e)

    def mostrar(self, d, modo):
        a, r = d["atual"], d["ref"]
        self.sel_a.definir(a["periodo"])
        self.sel_r.definir(r["periodo"], sugestao=E.sugerir_comparacao(a["periodo"]))  # a sugestão sempre está na lista
        self.tipo.definir(a["periodo"])
        # tempo
        comecou = a["analisado"][2] > 0
        self.k_tempo.titulo.setText(f"Tempo estudado · {a['rotulo']}")
        self.k_tempo.valor.setText(E.fmt_duracao(a["total_s"]) if comecou else "—")
        dias_txt = f"{a['dias']} {'dia analisado' if a['dias'] == 1 else 'dias analisados'}"
        self.k_tempo.sub.setText(f"{dias_txt} · {a['dias_estudados']} com estudo" if comecou else "O período ainda não começou.")
        # diferença (linguagem direta; cor só indica a direção)
        if comecou:
            preencher_diferenca(self.k_dif, {**d, "ref_total_s": r["total_s"]}, relacao(r["rotulo"]))
        else:
            self.k_dif.valor.setText("—")
            self.k_dif.sub.setText("")
        # gráfico
        tipo = a["periodo"].tipo
        onde = {"semana": "na semana", "mes": "no mês"}.get(tipo, "no período")
        self.g_titulo.setText(f"Ritmo acumulado {onde}" if modo == "ritmo" else "Total por período")
        if d["corte"]:
            dia = a["periodo"].ini + timedelta(days=d["corte"] - 1)
            ate = V.DIAS_SEMANA[dia.weekday()] if tipo == "semana" else f"o dia {d['corte']} ({dia.strftime('%d/%m')})"
            self.g_sub.setText(f"Comparação até {ate}")
        elif not d["mesma_duracao"]:
            self.g_sub.setText(f"Períodos completos · {a['dias']} e {r['dias']} dias")
        else:
            self.g_sub.setText(f"Períodos completos · {a['dias']} dias cada")
        self.b_total.setChecked(modo == "total")
        self.b_ritmo.setChecked(modo == "ritmo")
        self.grafico.definir(d, modo)
        self.frases.setText("\n".join(d["frases"]))
        # atividades
        limpar(self.grupos)
        self.sec_ativ.sub.setText(f"{len(d['atividades'])} {'grupo' if len(d['atividades']) == 1 else 'grupos'} · {a['rotulo']}")
        for g in d["atividades"]:
            self.grupos.addWidget(GrupoAtividade(g))
        if not d["atividades"]:
            self.grupos.addWidget(texto(V.VAZIO["atividades"], "apoio", tom="mut"))



# ====================================================================== histórico
class LinhaSessao(CartaoCor):
    """Uma sessão no histórico: horário | disciplina | atividade | origem | duração. Clique ou foco seleciona;
    setas para cima/baixo andam pela lista; Enter ou duplo clique corrigem (só registros manuais)."""
    selecionada = Signal(object)
    corrigir = Signal(int)
    mover = Signal(object, int)

    def __init__(self, x):
        # linha "lisa" como na lista de referência: sem fundo nem borda; seleção com fundo ciano translúcido
        super().__init__(fundo=QColor(0, 0, 0, 0), borda=QColor(0, 0, 0, 0), raio=8, realce=_alfa(P["acao"], 140), focavel=True)
        self.estilo_selecao(_alfa(P["acao"], 38), _alfa(P["acao"], 90))
        self.x = x
        self.setFixedHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 4, 12, 4)
        h.setSpacing(10)
        h.addWidget(RotuloIcone("hora", P["tx2"], 16))
        hora = texto(E.hora_registro(x), "compacto", peso="forte")
        hora.setFixedWidth(42)
        h.addWidget(hora)
        h.addWidget(separador_v())
        h.addWidget(texto(x["disciplina"] + (" (arquivada)" if x["arquivada"] else ""), "compacto", elidir=True), 4)
        h.addWidget(separador_v())
        h.addWidget(texto(E.atividade(x), "compacto", tom="mut" if x["tarefa_apagada"] or x["na_lixeira"] else None, elidir=True), 4)
        h.addWidget(separador_v())
        orig = texto(x["origem_nome"], "compacto", elidir=True)
        orig.setFixedWidth(118)
        h.addWidget(orig)
        dur = texto(E.fmt_duracao(x["tempo_s"]), "compacto", peso="forte")
        dur.setFixedWidth(62)
        dur.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(dur)
        txt = (f"{E.hora_registro(x)}, {x['disciplina']}, {E.atividade(x)}, {x['origem_nome']}, {E.fmt_duracao(x['tempo_s'])}"
               + (". Enter corrige o registro" if x["editavel"] else ""))
        self.setAccessibleName(txt)
        self.setToolTip(txt)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.selecionada.emit(self.x)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.x["editavel"]:
            self.corrigir.emit(self.x["id"])

    def focusInEvent(self, e):
        self.selecionada.emit(self.x)
        super().focusInEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.mover.emit(self, -1 if e.key() == Qt.Key.Key_Up else 1)
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.x["editavel"]:
            self.corrigir.emit(self.x["id"])
        elif e.key() == Qt.Key.Key_Space:
            self.selecionada.emit(self.x)
        else:
            super(CartaoCor, self).keyPressEvent(e)


def _alfa(cor, a):
    c = QColor(cor)
    c.setAlpha(a)
    return c


class DetalhesRegistro(QFrame):
    """Painel 'Detalhes do registro' (à direita): disciplina, atividade, data, horário, origem, sessão, duração e
    observações. 'Corrigir registro' só para lançamentos manuais."""
    corrigir = Signal(int)

    def __init__(self):
        super().__init__()
        self.setProperty("sup", "painelG")
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 18, 16)
        v.setSpacing(10)
        v.addWidget(texto("Detalhes do registro", "secao"))
        v.addWidget(_linha_h())
        self.vazio = texto(V.VAZIO["selecione"], "apoio", tom="mut", quebra=True)
        v.addWidget(self.vazio)
        self.corpo = QWidget()
        vc = QVBoxLayout(self.corpo)
        vc.setContentsMargins(0, 0, 0, 0)
        vc.setSpacing(10)
        l1 = QHBoxLayout()
        l1.setSpacing(12)
        self.ic = QuadroIcone("livro", P["acao"], 40)
        l1.addWidget(self.ic)
        self.disc = texto("", "destaque", elidir=True)
        l1.addWidget(self.disc, 1)
        vc.addLayout(l1)
        l2 = QHBoxLayout()
        l2.setSpacing(12)
        l2.addSpacing(10)
        l2.addWidget(RotuloIcone(DV.icone("documento"), P["tx2"], 20))
        l2.addSpacing(6)
        self.ativ = texto("", "corpo", peso="forte", elidir=True)
        l2.addWidget(self.ativ, 1)
        vc.addLayout(l2)
        vc.addWidget(_linha_h())
        self.grade = QGridLayout()
        self.grade.setHorizontalSpacing(18)
        self.grade.setVerticalSpacing(8)
        self.campos = {}
        for i, k in enumerate(("Data", "Horário", "Origem", "Sessão", "Duração", "Notas")):
            r = texto(k, "compacto", tom="mut")
            val = texto("", "compacto", quebra=True)
            self.grade.addWidget(r, i, 0, Qt.AlignmentFlag.AlignTop)
            self.grade.addWidget(val, i, 1)
            self.campos[k] = (r, val)
        self.grade.setColumnStretch(1, 1)
        vc.addLayout(self.grade)
        vc.addWidget(_linha_h())
        self.b_corrigir = QPushButton("Corrigir registro")
        marcar(self.b_corrigir, variante="secundario")
        com_icone(self.b_corrigir, "editar", P["tx"], 15)
        self.b_corrigir.setMinimumHeight(V.ALTURA_ACAO)
        vc.addWidget(self.b_corrigir)
        self.nota = texto("", "legenda", tom="fraco", quebra=True)
        vc.addWidget(self.nota)
        v.addWidget(self.corpo)
        v.addStretch(1)
        self.x = None
        self.b_corrigir.clicked.connect(lambda: self.x and self.corrigir.emit(self.x["id"]))
        self.mostrar(None, {})

    def mostrar(self, x, discs):
        self.x = x
        self.vazio.setVisible(x is None)
        self.corpo.setVisible(x is not None)
        if x is None:
            return
        d = discs.get(x["did"]) or {}
        self.ic.definir(DV.icone(d.get("icone")) if x["did"] else "categoria", d.get("cor") or P["acao"])
        self.disc.setText(x["disciplina"] + (" (arquivada)" if x["arquivada"] else ""))
        self.ativ.setText(E.atividade(x))
        hora = E.hora_registro(x)
        vals = {"Data": E.data_longa(x["data"]),
                "Horário": "Sem horário (só a duração)" if hora == "—" else (f"{hora} às {x['fim'][11:16]}" if x["fim"] else hora),
                "Origem": x["origem_nome"], "Sessão": E.situacao_sessao(x), "Duração": E.fmt_duracao(x["tempo_s"]),
                "Notas": x["observacoes"] or ""}
        for k, (r, val) in self.campos.items():
            val.setText(vals[k])
            r.setVisible(bool(vals[k]))
            val.setVisible(bool(vals[k]))
        self.b_corrigir.setEnabled(x["editavel"])
        self.nota.setText(V.NOTA_CORRIGIR[bool(x["editavel"])])
        self.setAccessibleDescription(f"{self.disc.text()}, {self.ativ.text()}, {vals['Data']}, {vals['Duração']}")


def _linha_h():
    s = QFrame()
    s.setObjectName("sepH")
    s.setFixedHeight(1)
    return s


class VistaHistorico(QWidget):
    """Histórico no padrão da aba Disciplinas: filtros e faixa de totais no topo, sessões agrupadas por dia à esquerda e
    os detalhes da sessão selecionada à direita (abaixo, em janelas estreitas)."""
    periodo_mudou = Signal(object)
    disciplina_mudou = Signal(object)
    origem_mudou = Signal(object)
    carregar_mais = Signal()
    editar = Signal(int)

    def __init__(self, hoje_fn):
        super().__init__()
        self.hoje_fn, self.sel_id, self.linhas, self._discs = hoje_fn, None, [], {}
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        barra = QWidget()
        fl = FlowLayout(barra, 12, 8)
        self.nav = NavPeriodo(hoje_fn, "Período")
        self.tipo = ComboTipo(hoje_fn)
        self.disc = combo("Filtrar por disciplina", [("Todas as disciplinas", None)], 210)
        self.origem = combo("Filtrar por origem", [("Todas as origens", None)], 180)
        fl.addWidget(self.nav)
        fl.addWidget(separador_v())
        fl.addWidget(self.tipo)
        fl.addWidget(self.disc)
        fl.addWidget(self.origem)
        v.addWidget(barra)
        faixa = QFrame()
        faixa.setProperty("sup", "painel")
        hf = QHBoxLayout(faixa)
        hf.setContentsMargins(18, 10, 18, 10)
        self.resumo = texto("", "compacto", peso="forte", elidir=True)
        hf.addWidget(self.resumo, 1)
        v.addWidget(faixa)
        # lista (esquerda)
        self.c_lista = QFrame()
        self.c_lista.setProperty("sup", "painelG")  # mesmo painel da lista/detalhe da aba Disciplinas
        vl = QVBoxLayout(self.c_lista)
        vl.setContentsMargins(12, 14, 12, 12)
        vl.setSpacing(8)
        t = texto("Registros do período", "secao")
        t.setContentsMargins(6, 0, 0, 0)
        vl.addWidget(t)
        vl.addWidget(_linha_h())
        self.rolagem = QScrollArea()
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setFrameShape(QFrame.Shape.NoFrame)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        miolo = QWidget()
        self.lista = QVBoxLayout(miolo)
        self.lista.setContentsMargins(0, 0, 6, 0)
        self.lista.setSpacing(2)
        self.lista.addStretch(1)
        self.rolagem.setWidget(miolo)
        self.rolagem.setMinimumHeight(300)
        vl.addWidget(self.rolagem, 1)
        self.b_mais = QPushButton("Carregar mais")
        marcar(self.b_mais, variante="secundario")
        vl.addWidget(self.b_mais)
        # detalhes (direita)
        self.det = DetalhesRegistro()
        self.grade = QGridLayout()
        self.grade.setSpacing(14)
        v.addLayout(self.grade, 1)
        self._lado = None
        self._arrumar(True)
        self.nav.mudou.connect(self.periodo_mudou)
        self.tipo.mudou.connect(self.periodo_mudou)
        self.disc.currentIndexChanged.connect(lambda _: self.disciplina_mudou.emit(self.disc.currentData()))
        self.origem.currentIndexChanged.connect(lambda _: self.origem_mudou.emit(self.origem.currentData()))
        self.b_mais.clicked.connect(self.carregar_mais)
        self.det.corrigir.connect(self.editar)

    def _arrumar(self, forcar=False):
        lado = self.width() >= V.HISTORICO_LADO_A_LADO
        if lado == self._lado and not forcar:
            return
        self._lado = lado
        self.grade.removeWidget(self.c_lista)
        self.grade.removeWidget(self.det)
        self.grade.addWidget(self.c_lista, 0, 0)
        if lado:
            self.grade.addWidget(self.det, 0, 1)
            self.grade.setColumnStretch(0, 3)
            self.grade.setColumnStretch(1, 2)
        else:
            self.grade.addWidget(self.det, 1, 0)
            self.grade.setColumnStretch(1, 0)

    def resizeEvent(self, e):
        self._arrumar()
        super().resizeEvent(e)

    def opcoes(self, disciplinas, origens):
        """Disciplinas (inclusive arquivadas) e só as origens que existem no banco."""
        self._discs = {d["id"]: d for d in disciplinas}
        opcoes_disciplinas(self.disc, disciplinas)
        atual = self.origem.currentData()
        self.origem.blockSignals(True)
        self.origem.clear()
        self.origem.addItem("Todas as origens", None)
        for k in origens:
            self.origem.addItem(E.ORIGENS[k], k)
        self.origem.blockSignals(False)
        selecionar_dado(self.origem, atual)

    def _selecionar(self, x):
        self.sel_id = x["id"]
        for ln in self.linhas:
            ln.definir_selecionado(ln.x["id"] == self.sel_id)
        self.det.mostrar(x, self._discs)

    def _mover(self, linha, passo):
        i = self.linhas.index(linha) + passo
        if 0 <= i < len(self.linhas):
            self._selecionar(self.linhas[i].x)  # não depende só do evento de foco
            self.linhas[i].setFocus(Qt.FocusReason.TabFocusReason)
            self.rolagem.ensureWidgetVisible(self.linhas[i])

    def mostrar(self, h, periodo, disciplina_id, origem):
        self.nav.definir(periodo)
        self.tipo.definir(periodo)
        selecionar_dado(self.disc, disciplina_id)
        selecionar_dado(self.origem, origem)
        n = h["registros"]
        self.resumo.setText(f"{E.fmt_duracao(h['total_s'])} estudadas · {n} {'registro' if n == 1 else 'registros'}" if n
                            else V.VAZIO["filtros"])
        limpar(self.lista)
        self.linhas = []
        for g in E.agrupar_por_dia(h["itens"], self.hoje_fn()):
            cab = QHBoxLayout()
            cab.setContentsMargins(8, 8, 0, 2)
            cab.setSpacing(10)
            cab.addWidget(RotuloIcone("prazo", P["tx2"], 18))
            cab.addWidget(texto(g["titulo"], "corpo", peso="forte"), 1)
            caixa = QWidget()
            caixa.setLayout(cab)
            self.lista.addWidget(caixa)
            self.lista.addWidget(_linha_h())
            for x in g["itens"]:
                ln = LinhaSessao(x)
                ln.selecionada.connect(self._selecionar)
                ln.corrigir.connect(self.editar)
                ln.mover.connect(self._mover)
                self.lista.addWidget(ln)
                self.linhas.append(ln)
        if not h["itens"]:
            self.lista.addWidget(texto(V.VAZIO["filtros"], "apoio", tom="mut"))
        self.lista.addStretch(1)
        self.b_mais.setVisible(h["tem_mais"])
        alvo = next((ln.x for ln in self.linhas if ln.x["id"] == self.sel_id), self.linhas[0].x if self.linhas else None)
        if alvo:
            self._selecionar(alvo)
        else:
            self.sel_id = None
            self.det.mostrar(None, self._discs)
