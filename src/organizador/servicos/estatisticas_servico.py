"""Estatísticas de estudo: períodos, comparação, totais, gráficos e histórico — tudo calculado aqui, sem Qt.

Fonte única: o histórico do Foco (tabela sessao_foco), com a MESMA regra de contagem do FocoServico (`VALIDO`):
entra o tempo efetivamente estudado de sessões encerradas (Pomodoro, cronômetro livre, finalizadas antes do fim e
registros manuais); ficam de fora pausas, sessões canceladas/descartadas e sessões em andamento ou pausadas.

Vínculo com a disciplina: o mesmo do Foco (`_EF_ID`). O tempo acompanha a disciplina ATUAL da tarefa; se a tarefa foi
apagada de vez, vale a disciplina gravada na sessão; sem vínculo, o grupo "Sem disciplina".

Consistência: visão geral, gráficos, detalhe e histórico usam o mesmo filtro (`_filtro`) e as agregações são feitas sobre
o mesmo conjunto de linhas; a paginação do histórico só limita a lista, nunca os totais (que vêm de um SUM à parte).
"""
from collections import OrderedDict, namedtuple
from datetime import date, timedelta

from organizador.servicos.foco_servico import _DE, _EF_ID, _EF_NOME, ORIGEM, SEM_DISCIPLINA, VALIDO

ORIGENS = OrderedDict([("pomodoro", "Pomodoro"), ("livre", "Cronômetro livre"), ("manual", "Manual")])
TIPOS = OrderedDict([("semana", "Semana"), ("mes", "Mês"), ("intervalo", "Intervalo")])
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
         "dezembro"]
MESES_ABREV = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
DIAS_ABREV = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
MAX_DIAS_DIARIO = 62  # acima disso o gráfico "Tempo por dia" agrupa por semana (os totais não mudam)
ESTAVEL_S = 60  # diferença menor que 1 minuto = mesmo tempo
N_RECENTES = 5  # "Últimos registros de estudo" (visão geral)
CFG_META = "estatisticas.meta_semanal_h"  # meta semanal (horas); independente da meta diária de sessões do Foco

Periodo = namedtuple("Periodo", "tipo ini fim")


# ---------------------------------------------------------------- períodos
def semana(ref: date) -> Periodo:
    """Segunda a domingo, intervalo inclusivo."""
    ini = ref - timedelta(days=ref.weekday())
    return Periodo("semana", ini, ini + timedelta(days=6))


def mes(ref: date) -> Periodo:
    ini = ref.replace(day=1)
    prox = (ini.replace(day=28) + timedelta(days=4)).replace(day=1)
    return Periodo("mes", ini, prox - timedelta(days=1))


def intervalo(a: date, b: date) -> Periodo:
    if b < a:
        a, b = b, a
    return Periodo("intervalo", a, b)


def dias(p: Periodo) -> int:
    return (p.fim - p.ini).days + 1


def deslocar(p: Periodo, n: int) -> Periodo:
    """O período n posições adiante (n<0: para trás). Semana: 7 dias; mês: mês de calendário; intervalo: mesma duração."""
    if p.tipo == "semana":
        return semana(p.ini + timedelta(days=7 * n))
    if p.tipo == "mes":
        m = p.ini.year * 12 + p.ini.month - 1 + n
        return mes(date(m // 12, m % 12 + 1, 1))
    d = dias(p)
    return intervalo(p.ini + timedelta(days=d * n), p.fim + timedelta(days=d * n))


def sugerir_comparacao(p: Periodo) -> Periodo:
    """Referência sugerida: a semana/o mês imediatamente anterior, ou o intervalo anterior com a mesma duração."""
    return deslocar(p, -1)


def efetivo(p: Periodo, hoje: date):
    """(início, fim, nº de dias) do trecho que já aconteceu. Período futuro: (início, None, 0)."""
    fim = min(p.fim, hoje)
    if fim < p.ini:
        return p.ini, None, 0
    return p.ini, fim, (fim - p.ini).days + 1


def em_andamento(p: Periodo, hoje: date) -> bool:
    """Ainda falta pelo menos um dia (no último dia o período já se compara inteiro)."""
    return p.ini <= hoje < p.fim


def _dm(d: date, ano=False) -> str:
    return f"{d.day} {MESES_ABREV[d.month - 1]}" + (f" {d.year}" if ano else "")


def datas_curtas(p: Periodo, hoje: date) -> str:
    """'16–22 nov', '28 nov – 4 dez', '29 dez 2025 – 4 jan 2026'. O ano aparece quando não é o ano corrente."""
    ano = p.ini.year != hoje.year or p.fim.year != hoje.year
    if p.ini == p.fim:
        return _dm(p.ini, ano)
    if p.ini.year != p.fim.year:
        return f"{_dm(p.ini, True)} – {_dm(p.fim, True)}"
    if p.ini.month == p.fim.month:
        return f"{p.ini.day}–{_dm(p.fim, ano)}"
    return f"{_dm(p.ini)} – {_dm(p.fim, ano)}"


def datas_seletor(p: Periodo) -> str:
    """Texto dos seletores, sempre com o ano: '23–29 nov 2026', '30 nov–6 dez 2026', '29 dez 2025–4 jan 2026',
    'Dezembro 2026' (mês)."""
    if p.tipo == "mes":
        return f"{MESES[p.ini.month - 1].capitalize()} {p.ini.year}"
    if p.ini == p.fim:
        return _dm(p.ini, True)
    if p.ini.year != p.fim.year:
        return f"{_dm(p.ini, True)}–{_dm(p.fim, True)}"
    if p.ini.month == p.fim.month:
        return f"{p.ini.day}–{_dm(p.fim, True)}"
    return f"{_dm(p.ini)}–{_dm(p.fim, True)}"


DIAS_SEMANA_ABREV = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def data_longa(iso: str) -> str:
    """'2026-12-03' -> '3 de dezembro de 2026'."""
    d = date.fromisoformat(iso[:10])
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def cabecalho_dia(iso: str, hoje: date) -> str:
    """Grupo do histórico: 'Qui, 3 de dezembro' (com o ano quando não é o corrente)."""
    d = date.fromisoformat(iso[:10])
    return f"{DIAS_SEMANA_ABREV[d.weekday()]}, {d.day} de {MESES[d.month - 1]}" + (f" de {d.year}" if d.year != hoje.year else "")


def hora_registro(x) -> str:
    """'17:20', ou '—' para registro manual lançado só com a duração (sem horário)."""
    return "—" if x["inicio"][11:16] == "00:00" and not x["fim"] else x["inicio"][11:16]


def atividade(x) -> str:
    """Atividade do registro: título da tarefa (o gravado, se ela foi excluída) ou 'Estudo direto'."""
    if x["alvo"] == "disciplina":
        return "Estudo direto"
    t = x["titulo_gravado"] if x["tarefa_apagada"] else x["titulo"]
    return t + (" (excluída)" if x["tarefa_apagada"] or x["na_lixeira"] else "")


def situacao_sessao(x) -> str:
    """Como a sessão terminou (informação do detalhe do registro)."""
    if x["origem"] == "manual":
        return "Lançamento manual"
    if x["origem"] == "livre":
        return "Encerrada pelo usuário"
    return "Pomodoro completo" if x["natural"] else "Encerrada antes do fim"


def agrupar_por_dia(itens, hoje: date) -> list:
    """[{data, titulo, itens}] na ordem recebida (mais recente primeiro), um grupo por dia."""
    grupos = []
    for x in itens:
        if not grupos or grupos[-1]["data"] != x["data"]:
            grupos.append({"data": x["data"], "titulo": cabecalho_dia(x["data"], hoje), "itens": []})
        grupos[-1]["itens"].append(x)
    return grupos


def rotulo_seletor(p: Periodo, hoje: date) -> str:
    """Itens dos seletores 'Período atual' e 'Comparar com': a semana (ou o mês) em curso aparece como 'Semana atual'
    ('Mês atual') e pode ser escolhida também como comparação; as demais, pelas datas ('23–29 nov 2026')."""
    if p.tipo == "semana" and p == semana(hoje):
        return "Semana atual"
    if p.tipo == "mes" and p == mes(hoje):
        return "Mês atual"
    return datas_seletor(p)


def datas_completas(p: Periodo) -> str:
    f = lambda d: d.strftime("%d/%m/%Y")
    return f(p.ini) if p.ini == p.fim else f"{f(p.ini)} – {f(p.fim)}"


def rotulo(p: Periodo, hoje: date) -> str:
    """Nome do período pela posição no calendário local: 'Semana atual', 'Semana anterior', 'Mês atual'... ou as datas."""
    if p.tipo == "semana":
        atual = semana(hoje)
        if p == atual:
            return "Semana atual"
        if p == deslocar(atual, -1):
            return "Semana anterior"
    elif p.tipo == "mes":
        atual = mes(hoje)
        if p == atual:
            return "Mês atual"
        if p == deslocar(atual, -1):
            return "Mês anterior"
        nome = MESES[p.ini.month - 1].capitalize()
        return nome if p.ini.year == hoje.year else f"{nome} {p.ini.year}"
    return datas_curtas(p, hoje)


def no_texto(r: str) -> str:
    """Rótulo dentro de uma frase: nome de mês em minúscula ('Setembro 2025' -> 'setembro 2025')."""
    return r[0].lower() + r[1:] if r.split(" ")[0].lower() in MESES else r


def com_preposicao(r: str) -> str:
    """'Semana anterior' -> 'na semana anterior'; 'Mês atual' -> 'no mês atual'; '16–22 nov' -> 'em 16–22 nov'."""
    if r.startswith("Semana"):
        return "na " + r[0].lower() + r[1:]
    if r.startswith("Mês"):
        return "no " + r[0].lower() + r[1:]
    return "em " + no_texto(r)


def fmt_duracao(s: int) -> str:
    """'2h 35min', '45min', '1h', '0min'; abaixo de 1 minuto (mas maior que zero): '< 1min'."""
    s = int(round(s or 0))
    if 0 < s < 60:
        return "< 1min"
    m = s // 60
    if m < 60:
        return f"{m}min"
    return f"{m // 60}h" if m % 60 == 0 else f"{m // 60}h {m % 60}min"


def fmt_diferenca(s: int) -> str:
    return fmt_duracao(abs(s))


def texto_comparacao(c: dict) -> str:
    """Linha curta da visão geral: '1h 20min a mais que na semana anterior' — "anterior" em relação ao período
    ESCOLHIDO (a mesma referência sugerida no detalhe, com a mesma regra de corte)."""
    onde = c["onde_ref"]
    if c["ref_total_s"] == 0 and c["diferenca_s"] == 0:
        return f"Sem registros também {onde}"
    if c["ref_total_s"] == 0:
        return f"Nenhum registro {onde}"
    if c["tendencia"] == "estavel":
        txt = f"Mesmo tempo que {onde}"
    else:
        txt = f"{fmt_diferenca(c['diferenca_s'])} {'a mais' if c['diferenca_s'] > 0 else 'a menos'} que {onde}"
    return txt + (" (mesmos dias)" if c["corte"] else "")


def comparar(atual: Periodo, ref: Periodo, hoje: date) -> dict:
    """Trechos que entram na comparação. Período em andamento: o MESMO número de dias decorridos nos dois (corte).
    Períodos completos: cada um inteiro (se as durações diferem, `mesma_duracao` = False)."""
    ia, fa, na = efetivo(atual, hoje)
    ir, fr, nr = efetivo(ref, hoje)
    corte = None
    if em_andamento(atual, hoje):
        corte = na
        fr_c = min(ref.ini + timedelta(days=na - 1), ref.fim, hoje)
        fr, nr = (fr_c, (fr_c - ref.ini).days + 1) if fr_c >= ref.ini else (None, 0)
    return {"atual": (ia, fa, na), "ref": (ir, fr, nr), "corte": corte,
            "mesma_duracao": corte is not None or dias(atual) == dias(ref)}


# ---------------------------------------------------------------- serviço
class EstatisticasServico:
    def __init__(self, conn, foco, disciplinas):
        self.c, self.foco, self.d = conn, foco, disciplinas

    def hoje(self) -> date:
        return self.foco.agora().date()

    # ---------- base: um só filtro e uma só consulta para tudo ----------
    _SEL = (f"SELECT s.id, s.data, s.inicio, s.fim, s.tempo_focado_s AS tempo_s, s.concluida_naturalmente AS natural, "
            f"{ORIGEM} AS origem, s.alvo, s.tarefa_id, s.observacoes, s.disciplina_id AS disciplina_gravada_id, "
            f"COALESCE(t.titulo, s.tarefa_titulo) AS titulo, s.tarefa_titulo AS titulo_gravado, "
            f"(s.alvo='tarefa' AND t.id IS NULL) AS tarefa_apagada, (t.deleted_at IS NOT NULL) AS na_lixeira, "
            f"{_EF_ID} AS did, COALESCE(de.nome, {_EF_NOME}) AS disciplina, de.cor AS cor, de.arquivada AS arquivada, "
            f"t.categoria_id AS cat_id, c.nome AS categoria, c.cor AS cat_cor "
            f"{_DE} LEFT JOIN disciplina de ON de.id = ({_EF_ID}) LEFT JOIN categoria c ON c.id = t.categoria_id")

    @staticmethod
    def _filtro(ini, fim, disciplina_id=None, origem=None):
        w, p = [VALIDO, "s.tempo_focado_s > 0"], []
        if ini:
            w.append("s.data >= ?")
            p.append(ini.isoformat() if isinstance(ini, date) else ini)
        if fim:
            w.append("s.data <= ?")
            p.append(fim.isoformat() if isinstance(fim, date) else fim)
        if disciplina_id == SEM_DISCIPLINA:
            w.append(f"({_EF_ID}) IS NULL")
        elif disciplina_id is not None:
            w.append(f"({_EF_ID}) = ?")
            p.append(disciplina_id)
        if origem:
            if origem not in ORIGENS:
                raise ValueError("Origem desconhecida.")
            w.append(f"({ORIGEM}) = ?")
            p.append(origem)
        return " AND ".join(w), p

    def _linhas(self, ini, fim, disciplina_id=None, origem=None, limite=None, offset=0):
        if fim is None:  # período que ainda não começou
            return []
        w, p = self._filtro(ini, fim, disciplina_id, origem)
        q = f"{self._SEL} WHERE {w} ORDER BY s.inicio DESC, s.id DESC"
        if limite:
            q += " LIMIT ? OFFSET ?"
            p += [limite, offset]
        out = []
        for r in self.c.execute(q, p):
            x = dict(r)
            x["tarefa_apagada"], x["na_lixeira"], x["arquivada"] = bool(x["tarefa_apagada"]), bool(x["na_lixeira"]), bool(x["arquivada"])
            x["disciplina"] = x["disciplina"] or "Sem disciplina"
            x["origem_nome"] = ORIGENS[x["origem"]]
            x["editavel"] = x["origem"] == "manual"
            out.append(x)
        return out

    def _totais(self, ini, fim, disciplina_id=None, origem=None) -> dict:
        if fim is None:
            return {"total_s": 0, "registros": 0, "dias_estudados": 0}
        w, p = self._filtro(ini, fim, disciplina_id, origem)
        r = self.c.execute(f"SELECT COALESCE(SUM(s.tempo_focado_s), 0), COUNT(*), COUNT(DISTINCT s.data) {_DE} "
                           f"LEFT JOIN disciplina de ON de.id = ({_EF_ID}) WHERE {w}", p).fetchone()
        return {"total_s": int(r[0]), "registros": int(r[1]), "dias_estudados": int(r[2])}

    # ---------- medidas separadas do tempo ----------
    def tarefas_concluidas(self, ini, fim) -> int:
        """Tarefas principais concluídas no trecho (data registrada da conclusão). Medida diferente de tempo e de sessões."""
        if fim is None:
            return 0
        r = self.c.execute("SELECT COUNT(*) FROM tarefa WHERE tarefa_pai_id IS NULL AND deleted_at IS NULL AND status='concluida' "
                           "AND concluida_em IS NOT NULL AND substr(concluida_em,1,10) BETWEEN ? AND ?",
                           (ini.isoformat(), fim.isoformat())).fetchone()
        return int(r[0])

    def tarefas_planejadas(self, disciplina_id, ini, fim) -> dict:
        """Tarefas principais da disciplina com prazo no trecho analisado (sem canceladas e sem lixeira). Concluída = a
        conclusão registrada ocorreu até o fim do trecho. É um recálculo com os prazos e estados ATUAIS das tarefas."""
        if fim is None:
            return {"planejadas": 0, "concluidas": 0, "taxa": None}
        cond = "disciplina_id IS NULL" if disciplina_id == SEM_DISCIPLINA else "disciplina_id = ?"
        p = [fim.isoformat(), ini.isoformat(), fim.isoformat()] + ([] if disciplina_id == SEM_DISCIPLINA else [disciplina_id])
        r = self.c.execute(
            "SELECT COUNT(*), COALESCE(SUM(CASE WHEN status='concluida' AND concluida_em IS NOT NULL "
            "AND substr(concluida_em,1,10) <= ? THEN 1 ELSE 0 END), 0) FROM tarefa "
            "WHERE tarefa_pai_id IS NULL AND deleted_at IS NULL AND status != 'cancelada' AND prazo IS NOT NULL "
            f"AND substr(prazo,1,10) BETWEEN ? AND ? AND {cond}", p).fetchone()
        n, c = int(r[0]), int(r[1])
        return {"planejadas": n, "concluidas": c, "taxa": round(100 * c / n) if n else None}

    # ---------- meta semanal (opcional) ----------
    def meta_semanal_h(self) -> float:
        r = self.c.execute("SELECT valor FROM configuracao WHERE chave=?", (CFG_META,)).fetchone()
        try:
            return max(0.0, float(r[0])) if r else 0.0
        except ValueError:
            return 0.0

    def definir_meta_semanal(self, horas):
        horas = float(horas)
        if not 0 <= horas <= 168:
            raise ValueError("A meta semanal deve ficar entre 0 e 168 horas.")
        self.c.execute("INSERT INTO configuracao(chave, valor) VALUES(?, ?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
                       (CFG_META, f"{horas:g}"))
        self.c.commit()

    # ---------- visão geral ----------
    def _cores(self):
        return {d["id"]: d for d in self.d.listar()}

    @staticmethod
    def _composicao(dias_iso, comp_dia: dict) -> list:
        """Tempo de cada disciplina no(s) dia(s), em segundos, da maior para a menor. `pct` é calculado em segundos (sem
        arredondar), então os segmentos somam exatamente a coluna. Sem disciplina entra como um item a mais."""
        soma = {}
        for d in dias_iso:
            for did, item in comp_dia.get(d, {}).items():
                a = soma.setdefault(did, {**item, "tempo_s": 0})
                a["tempo_s"] += item["tempo_s"]
        itens = [x for x in soma.values() if x["tempo_s"] > 0]
        total = sum(x["tempo_s"] for x in itens)
        for x in itens:
            x["pct"] = 100 * x["tempo_s"] / total
        return sorted(itens, key=lambda x: (-x["tempo_s"], x["disciplina_id"] == SEM_DISCIPLINA, x["nome"].lower()))

    @classmethod
    def _serie(cls, p: Periodo, ef_fim, por_dia: dict, comp_dia=None):
        """Pontos do gráfico Tempo por dia (ou por semana, em intervalos longos). `futuro` = dia que ainda não chegou.
        `composicao` = tempo por disciplina do ponto (para o hover), já pronto: o mouse não consulta o banco."""
        comp_dia = comp_dia or {}
        out = []
        if dias(p) <= MAX_DIAS_DIARIO:
            d = p.ini
            while d <= p.fim:
                fut = ef_fim is None or d > ef_fim
                out.append({"ini": d, "fim": d, "tempo_s": 0 if fut else por_dia.get(d.isoformat(), 0), "futuro": fut,
                            "rotulo": DIAS_ABREV[d.weekday()] if p.tipo == "semana" else str(d.day),
                            "composicao": [] if fut else cls._composicao([d.isoformat()], comp_dia)})
                d += timedelta(days=1)
            return out
        d = p.ini
        while d <= p.fim:
            f = min(d + timedelta(days=6 - d.weekday()), p.fim)
            fut = ef_fim is None or d > ef_fim
            t = 0
            x = d
            while x <= f:
                t += por_dia.get(x.isoformat(), 0)
                x += timedelta(days=1)
            dias_iso = [(d + timedelta(days=k)).isoformat() for k in range((f - d).days + 1)]
            out.append({"ini": d, "fim": f, "tempo_s": t, "futuro": fut, "rotulo": d.strftime("%d/%m"),
                        "composicao": [] if fut else cls._composicao(dias_iso, comp_dia)})
            d = f + timedelta(days=1)
        return out

    def _total_trecho(self, ini, fim, disciplina_id, origem):
        return self._totais(ini, fim, disciplina_id, origem)["total_s"]

    def _contra_anterior(self, p, h, disciplina_id, origem) -> dict:
        """Tempo do período contra o imediatamente anterior (semana/mês/intervalo de mesma duração), com a mesma regra de
        corte do detalhe: período em andamento compara os mesmos dias decorridos nos dois."""
        ref = sugerir_comparacao(p)
        cmp = comparar(p, ref, h)
        tot_a = self._total_trecho(*cmp["atual"][:2], disciplina_id, origem) if cmp["atual"][1] else 0
        tot_r = self._total_trecho(*cmp["ref"][:2], disciplina_id, origem) if cmp["ref"][1] else 0
        dif = tot_a - tot_r
        onde_ref = {"semana": "na semana anterior", "mes": "no mês anterior"}.get(p.tipo, "no intervalo anterior")
        return {"rotulo_ref": rotulo(ref, h), "onde_ref": onde_ref, "atual_total_s": tot_a, "ref_total_s": tot_r,
                "diferenca_s": dif, "diferenca_pct": (100 * dif / tot_r) if tot_r else None, "corte": cmp["corte"],
                "dias": cmp["atual"][2], "tendencia": "estavel" if abs(dif) < ESTAVEL_S else ("aumento" if dif > 0 else "reducao")}

    def visao_geral(self, p: Periodo, disciplina_id=None, origem=None) -> dict:
        """Resumo do período. `disciplina_id` filtra TUDO (total, dias, gráficos), então as somas continuam batendo.
        `comparacao`: o mesmo cálculo do detalhe contra o período anterior (em andamento: mesmos dias decorridos)."""
        h = self.hoje()
        ini, fim, n = efetivo(p, h)
        linhas = self._linhas(ini, fim, disciplina_id, origem)
        por_dia, grupos = {}, OrderedDict()
        cores = self._cores()
        comp_dia = {}
        for x in linhas:
            por_dia[x["data"]] = por_dia.get(x["data"], 0) + x["tempo_s"]
            k = x["did"] if x["did"] is not None else SEM_DISCIPLINA
            # composição do dia por ID da disciplina (cor atual do cadastro; sem disciplina/sem cor = None -> neutra)
            c = comp_dia.setdefault(x["data"], {}).setdefault(k, {
                "disciplina_id": k, "nome": x["disciplina"] if k != SEM_DISCIPLINA else "Sem disciplina",
                "cor": (cores.get(k) or {}).get("cor") if k != SEM_DISCIPLINA else None, "tempo_s": 0})
            c["tempo_s"] += x["tempo_s"]
            g = grupos.setdefault(k, {"disciplina_id": k, "nome": x["disciplina"] if k != SEM_DISCIPLINA else "Sem disciplina",
                                      "cor": (cores.get(k) or {}).get("cor"), "arquivada": bool((cores.get(k) or {}).get("arquivada")),
                                      "tempo_s": 0, "registros": 0})
            g["tempo_s"] += x["tempo_s"]
            g["registros"] += 1
        total = sum(x["tempo_s"] for x in linhas)
        disc = sorted(grupos.values(), key=lambda g: (-g["tempo_s"], g["disciplina_id"] == SEM_DISCIPLINA, g["nome"].lower()))
        for g in disc:
            g["pct"] = 100 * g["tempo_s"] / total if total else 0
        meta_h = self.meta_semanal_h()
        return {"periodo": p, "comparacao": self._contra_anterior(p, h, disciplina_id, origem),
                # Produtividade: SEMPRE o tempo total de todas as disciplinas contra o período anterior (ignora o filtro)
                "produtividade": self._contra_anterior(p, h, None, origem),
                "recentes": linhas[:N_RECENTES], "disciplina_id": disciplina_id, "rotulo": rotulo(p, h), "datas": datas_completas(p), "hoje": h,
                "efetivo": (ini, fim, n), "em_andamento": em_andamento(p, h), "futuro": fim is None,
                "total_s": total, "registros": len(linhas), "dias_estudados": sum(1 for v in por_dia.values() if v > 0),
                "dias_decorridos": n, "media_dia_s": total / n if n else 0,
                "pomodoros": sum(1 for x in linhas if x["origem"] == "pomodoro" and x["natural"]),
                "tarefas_concluidas": self.tarefas_concluidas(ini, fim),
                "serie": self._serie(p, fim, por_dia, comp_dia), "por_disciplina": disc,
                "meta_semanal_s": int(meta_h * 3600) if (meta_h and p.tipo == "semana") else 0}

    # ---------- histórico ----------
    def historico(self, p: Periodo, disciplina_id=None, origem=None, limite=100, offset=0) -> dict:
        """Registros do período (mais recentes primeiro). `limite` pagina a LISTA; os totais são do período inteiro."""
        h = self.hoje()
        ini, fim, _ = efetivo(p, h)
        itens = self._linhas(ini, fim, disciplina_id, origem, limite=limite, offset=offset)
        tot = self._totais(ini, fim, disciplina_id, origem)
        return {**tot, "itens": itens, "tem_mais": offset + len(itens) < tot["registros"], "datas": datas_completas(p),
                "rotulo": rotulo(p, h)}

    def origens_presentes(self) -> list:
        """Origens que existem no banco (o filtro do histórico só oferece estas)."""
        q = f"SELECT DISTINCT {ORIGEM} FROM sessao_foco s WHERE {VALIDO}"
        tem = {r[0] for r in self.c.execute(q)}
        return [k for k in ORIGENS if k in tem]

    # ---------- detalhe da disciplina ----------
    def _lado(self, p: Periodo, ini, fim, n, disciplina_id, origem, h, corte):
        linhas = self._linhas(ini, fim, disciplina_id, origem)
        por_dia = {}
        for x in linhas:
            por_dia[x["data"]] = por_dia.get(x["data"], 0) + x["tempo_s"]
        serie, acum = [], 0
        for i in range(dias(p)):
            d = p.ini + timedelta(days=i)
            if fim is None or d > fim:
                serie.append({"data": d, "tempo_s": None, "acumulado_s": None, "futuro": d > h})
                continue
            t = por_dia.get(d.isoformat(), 0)
            acum += t
            serie.append({"data": d, "tempo_s": t, "acumulado_s": acum, "futuro": False})
        total = sum(x["tempo_s"] for x in linhas)
        return {"periodo": p, "rotulo": rotulo(p, h), "datas": datas_completas(p),
                "analisado": (ini, fim, n), "dias": n, "total_s": total, "media_dia_s": total / n if n else 0,
                "dias_estudados": sum(1 for v in por_dia.values() if v > 0), "serie": serie,
                "tarefas": self.tarefas_planejadas(disciplina_id, ini, fim), "linhas": linhas}

    def detalhe(self, disciplina_id, atual: Periodo, ref: Periodo = None, origem=None) -> dict:
        h = self.hoje()
        ref = ref or sugerir_comparacao(atual)
        cmp = comparar(atual, ref, h)
        a = self._lado(atual, *cmp["atual"], disciplina_id, origem, h, cmp["corte"])
        r = self._lado(ref, *cmp["ref"], disciplina_id, origem, h, cmp["corte"])
        if a["rotulo"] == r["rotulo"]:  # mesmos nomes (ex.: dois intervalos iguais em datas curtas): usa as datas completas
            a["rotulo"], r["rotulo"] = a["datas"], r["datas"]
        dif = a["total_s"] - r["total_s"]
        tend = "estavel" if abs(dif) < ESTAVEL_S else ("aumento" if dif > 0 else "reducao")
        if disciplina_id == SEM_DISCIPLINA:
            disc = {"id": SEM_DISCIPLINA, "nome": "Sem disciplina", "cor": None, "arquivada": False, "codigo": None, "icone": None}
        else:
            d = self.d.obter(disciplina_id) or {}
            disc = {"id": disciplina_id, "nome": d.get("nome", "Disciplina"), "cor": d.get("cor"),
                    "arquivada": bool(d.get("arquivada")), "codigo": d.get("codigo"), "icone": d.get("icone")}
        out = {"disciplina": disc, "atual": a, "ref": r, "corte": cmp["corte"], "mesma_duracao": cmp["mesma_duracao"],
               "em_andamento": em_andamento(atual, h), "hoje": h,
               "diferenca_s": dif, "diferenca_pct": (100 * dif / r["total_s"]) if r["total_s"] else None, "tendencia": tend,
               "atividades": self.atividades(a["linhas"])}
        out["frases"] = self.frases(out)
        return out

    @staticmethod
    def atividades(linhas) -> list:
        """Tempo por atividade: categorias das tarefas, 'Estudo direto' (na disciplina, sem tarefa), 'Sem categoria' e
        'Tarefas excluídas' (título gravado na sessão). Cada grupo traz as tarefas com tempo e participação."""
        total = sum(x["tempo_s"] for x in linhas)
        grupos = OrderedDict()
        for x in linhas:
            if x["alvo"] == "disciplina":
                k, nome, cor, tipo = "direto", "Estudo direto", None, "direto"
            elif x["tarefa_apagada"]:
                k, nome, cor, tipo = "excluidas", "Tarefas excluídas", None, "excluidas"
            elif x["cat_id"]:
                k, nome, cor, tipo = f"cat{x['cat_id']}", x["categoria"], x["cat_cor"], "categoria"
            else:
                k, nome, cor, tipo = "sem", "Sem categoria", None, "sem_categoria"
            g = grupos.setdefault(k, {"chave": k, "nome": nome, "cor": cor, "tipo": tipo, "tempo_s": 0, "itens": OrderedDict()})
            g["tempo_s"] += x["tempo_s"]
            if tipo != "direto":
                ik = x["tarefa_id"] if x["tarefa_id"] is not None else ("t", x["titulo_gravado"])
                titulo = x["titulo_gravado"] if x["tarefa_apagada"] else x["titulo"]
                it = g["itens"].setdefault(ik, {"titulo": titulo, "tempo_s": 0, "excluida": x["tarefa_apagada"] or x["na_lixeira"]})
                it["tempo_s"] += x["tempo_s"]
        out = []
        for g in sorted(grupos.values(), key=lambda g: -g["tempo_s"]):
            g["pct"] = 100 * g["tempo_s"] / total if total else 0
            itens = sorted(g["itens"].values(), key=lambda i: (-i["tempo_s"], i["titulo"].lower()))
            for i in itens:
                i["pct"] = 100 * i["tempo_s"] / total if total else 0
            g["itens"] = itens
            out.append(g)
        return out

    @staticmethod
    def frases(d) -> list:
        """Leitura direta do tempo estudado nos dois períodos (o que mudou e em que base de dias)."""
        a, r = d["atual"], d["ref"]
        ra, rr = com_preposicao(a["rotulo"]), com_preposicao(r["rotulo"])
        out = []
        if a["analisado"][2] == 0:
            out.append("Este período ainda não começou.")
        elif a["total_s"] == 0 and r["total_s"] == 0:
            out.append("Nenhum estudo registrado nos dois períodos.")
        elif r["total_s"] == 0:
            out.append(f"Você estudou {fmt_duracao(a['total_s'])} {ra}; {rr} não há registros.")
        elif d["tendencia"] == "estavel":
            out.append(f"Você estudou o mesmo tempo nos dois períodos ({fmt_duracao(a['total_s'])}).")
        else:
            mais = "a mais" if d["diferenca_s"] > 0 else "a menos"
            out.append(f"Você estudou {fmt_diferenca(d['diferenca_s'])} {mais} {ra} do que {rr}.")
        if d["corte"]:
            out.append(f"Comparação feita com os primeiros {d['corte']} {'dia' if d['corte'] == 1 else 'dias'} de cada período, "
                       "porque o atual ainda está em andamento.")
        elif not d["mesma_duracao"] and a["dias"] and r["dias"]:
            out.append(f"Os períodos cobrem {a['dias']} e {r['dias']} dias; por dia de calendário, "
                       f"{fmt_duracao(a['media_dia_s'])} e {fmt_duracao(r['media_dia_s'])}.")
        return out
