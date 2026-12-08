import calendar
import re
from datetime import date, datetime, timedelta

from organizador.servicos.semana_servico import nivel_carga

FMT = "%Y-%m-%d %H:%M:%S"
TIPO_TAREFA = "tarefa"
IMPORTANTES = ("prova", "entrega", "feriado")  # categorias que marcam o dia como "data importante"
HORA = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
COLUNAS = ("titulo", "descricao", "categoria", "data", "hora_inicio", "hora_fim", "disciplina_id", "local")
OPCIONAIS = ("descricao", "hora_inicio", "hora_fim", "disciplina_id", "local")
HORIZONTE_DIAS = 3650  # "próximos" olha até 10 anos à frente: nada fica oculto permanentemente


def deslocar_mes(ano: int, mes: int, delta: int):
    """Mês/ano deslocado `delta` meses (vira o ano corretamente, para qualquer delta)."""
    n = ano * 12 + (mes - 1) + delta
    return n // 12, n % 12 + 1


class CalendarioServico:
    """Calendário = eventos próprios (tabela `evento`) + tarefas com prazo (lidas da tabela `tarefa`, sem cópia).
    Cada item tem `origem` ('evento' ou 'tarefa') e o ID ORIGINAL; tarefas só são alteradas pelo serviço de tarefas."""

    def __init__(self, conn, tarefas, disciplinas, relogio=datetime.now, eventos=None):
        self.c, self.t, self.d, self.agora, self.ev = conn, tarefas, disciplinas, relogio, eventos

    def hoje(self) -> date:
        return self.agora().date()  # sempre dinâmico

    def _emite(self, tipo, id):
        if self.ev:
            self.ev.emitir("evento_alterado", tipo=tipo, id=id)

    # ---------- categorias ----------
    def categorias(self):
        return [dict(r) for r in self.c.execute("SELECT * FROM categoria_evento ORDER BY ordem")]

    # ---------- eventos: CRUD ----------
    @staticmethod
    def _normaliza(d):
        out = {}
        for k, v in d.items():
            if isinstance(v, str):
                v = v.strip()
                if k != "titulo" and v == "":
                    v = None
            out[k] = v
        return out

    def _valida(self, e):
        if not e.get("titulo"):
            raise ValueError("O nome do evento é obrigatório.")
        try:
            date.fromisoformat(e["data"])
        except (TypeError, ValueError):
            raise ValueError("Data inválida (use AAAA-MM-DD).")
        for k in ("hora_inicio", "hora_fim"):
            if e.get(k) and not HORA.fullmatch(e[k]):
                raise ValueError("Horário inválido (use HH:MM).")
        if e.get("hora_fim") and not e.get("hora_inicio"):
            raise ValueError("Informe o horário de início.")
        if e.get("hora_fim") and e["hora_fim"] < e["hora_inicio"]:
            raise ValueError("O término não pode ser anterior ao início.")
        if not self.c.execute("SELECT 1 FROM categoria_evento WHERE chave=?", (e.get("categoria"),)).fetchone():
            raise ValueError("Categoria inválida.")
        if e.get("disciplina_id") and not self.d.obter(e["disciplina_id"]):
            raise ValueError("Disciplina inexistente.")

    def criar_evento(self, titulo, data, categoria="outro", **opc) -> int:
        for k in opc:
            if k not in OPCIONAIS:
                raise ValueError(f"Campo desconhecido: {k}")
        e = self._normaliza({"titulo": titulo, "data": data, "categoria": categoria, **opc})
        self._valida(e)
        cols = [k for k in COLUNAS if k in e]
        agora = self.agora().strftime(FMT)
        cur = self.c.execute(f"INSERT INTO evento({','.join(cols)}, criado_em, atualizado_em) "
                             f"VALUES({','.join('?' * len(cols))}, ?, ?)", [e[k] for k in cols] + [agora, agora])
        self.c.commit()
        self._emite("criado", cur.lastrowid)
        return cur.lastrowid

    def obter_evento(self, id):
        r = self.c.execute("SELECT e.*, c.nome AS categoria_nome, c.cor FROM evento e "
                           "JOIN categoria_evento c ON c.chave = e.categoria WHERE e.id=?", (id,)).fetchone()
        return dict(r) if r else None

    def editar_evento(self, id, **d):
        atual = self.obter_evento(id)
        if not atual:
            raise ValueError("Evento não encontrado.")
        d = self._normaliza(d)
        for k in d:
            if k not in COLUNAS:
                raise ValueError(f"Campo desconhecido: {k}")
        self._valida({**atual, **d})  # valida o resultado final (ex.: início x término)
        if d:
            self.c.execute(f"UPDATE evento SET {','.join(k + '=?' for k in d)}, atualizado_em=? WHERE id=?",
                           list(d.values()) + [self.agora().strftime(FMT), id])
            self.c.commit()
        self._emite("editado", id)

    def excluir_evento(self, id):
        cur = self.c.execute("DELETE FROM evento WHERE id=?", (id,))
        self.c.commit()
        if cur.rowcount != 1:
            raise ValueError("Evento não encontrado.")
        self._emite("excluido", id)

    def eventos_periodo(self, inicio, fim):
        q = ("SELECT e.*, c.nome AS categoria_nome, c.cor FROM evento e JOIN categoria_evento c ON c.chave = e.categoria "
             "WHERE e.data BETWEEN ? AND ? ORDER BY e.data, e.hora_inicio, e.id")
        return [dict(r) for r in self.c.execute(q, (inicio, fim))]

    # ---------- itens unificados (eventos + tarefas) ----------
    def itens_periodo(self, inicio, fim, tipos=None, disciplina_id=None, busca=None):
        """Eventos e tarefas com prazo entre `inicio` e `fim` (ISO). Filtros combináveis: `tipos` (conjunto de
        'tarefa' e/ou chaves de categoria; None = todos), `disciplina_id` (None = todas) e `busca` (texto livre, sem
        distinguir maiúsculas: procura no nome, descrição, local e disciplina)."""
        disc = {d["id"]: d["nome"] for d in self.d.listar()}
        cats = {c["chave"]: c for c in self.categorias()}
        out = []
        for e in self.eventos_periodo(inicio, fim):
            out.append({"origem": "evento", "id": e["id"], "titulo": e["titulo"], "data": e["data"], "hora": e["hora_inicio"],
                        "hora_fim": e["hora_fim"], "tipo": e["categoria"], "tipo_nome": e["categoria_nome"], "cor": e["cor"],
                        "disciplina_id": e["disciplina_id"], "disciplina_nome": disc.get(e["disciplina_id"]),
                        "descricao": e["descricao"], "local": e["local"], "prioridade": None, "status": None, "concluido": False})
        for t in self.t.listar(prazo_de=inicio, prazo_ate=fim):  # tarefas na lixeira já ficam de fora
            if t["status"] == "cancelada":
                continue
            tipo = t["tipo"] if t["tipo"] in cats else TIPO_TAREFA  # origem (tarefa) e tipo (categoria) são independentes
            out.append({"origem": "tarefa", "id": t["id"], "titulo": t["titulo"], "data": t["prazo"], "hora": t["hora"],
                        "hora_fim": None, "tipo": tipo, "tipo_nome": cats[tipo]["nome"] if tipo in cats else "Tarefa",
                        "cor": cats[tipo]["cor"] if tipo in cats else None,
                        "disciplina_id": t["disciplina_id"], "disciplina_nome": disc.get(t["disciplina_id"]),
                        "descricao": t["descricao"], "local": None, "prioridade": t["prioridade"], "status": t["status"],
                        "concluido": t["status"] == "concluida"})
        out = [i for i in out if (tipos is None or i["tipo"] in tipos)
               and (disciplina_id is None or i["disciplina_id"] == disciplina_id)]
        if busca and busca.strip():
            q = busca.strip().lower()
            out = [i for i in out if any(q in (i[k] or "").lower() for k in ("titulo", "descricao", "local", "disciplina_nome"))]
        return sorted(out, key=lambda i: (i["data"], i["hora"] or "99:99", 0 if i["origem"] == "evento" else 1, i["titulo"].lower()))

    def dia(self, data, tipos=None, disciplina_id=None, busca=None):
        return self.itens_periodo(data, data, tipos, disciplina_id, busca)

    def mes(self, ano, mes, tipos=None, disciplina_id=None, busca=None) -> dict:
        """Grade mensal (semanas de segunda a domingo, incluindo dias dos meses vizinhos) com os indicadores de cada dia."""
        semanas = calendar.Calendar(0).monthdatescalendar(ano, mes)
        itens = self.itens_periodo(semanas[0][0].isoformat(), semanas[-1][-1].isoformat(), tipos, disciplina_id, busca)
        por_dia = {}
        for it in itens:
            por_dia.setdefault(it["data"], []).append(it)
        hoje, grade = self.hoje().isoformat(), []
        for sem in semanas:
            linha = []
            for d in sem:
                its = por_dia.get(d.isoformat(), [])
                pend = [i for i in its if not i["concluido"]]  # a carga conta o que ainda está por fazer
                linha.append({"data": d.isoformat(), "dia": d.day, "no_mes": d.month == mes, "hoje": d.isoformat() == hoje,
                              "total": len(its), "pendentes": len(pend),
                              "eventos": sum(i["origem"] == "evento" for i in its),
                              "tarefas": sum(i["origem"] == "tarefa" for i in its),
                              "carga": nivel_carga(len(pend)),
                              "itens": its,  # itens reais (com ID original e origem) para as etiquetas da grade
                              "importantes": sorted({i["tipo"] for i in its if i["tipo"] in IMPORTANTES}),
                              "marcas": [{"origem": i["origem"], "cor": i["cor"], "concluido": i["concluido"]} for i in its]})
            grade.append(linha)
        return {"ano": ano, "mes": mes, "semanas": grade}

    def proximos(self, limite=8, tipos=None, disciplina_id=None) -> dict:
        """Itens futuros em ordem cronológica (sem tarefas concluídas, sem o que já passou hoje).
        Retorna {'itens': primeiros `limite` (None = todos), 'total': quantidade total}."""
        agora = self.agora()
        hoje, hora = agora.date(), agora.strftime("%H:%M")
        fim = hoje + timedelta(days=HORIZONTE_DIAS)
        res = []
        for it in self.itens_periodo(hoje.isoformat(), fim.isoformat(), tipos, disciplina_id):
            if it["concluido"]:
                continue
            if it["data"] == hoje.isoformat() and it["hora"] and (it["hora_fim"] or it["hora"]) < hora:
                continue  # já terminou hoje
            dias = (date.fromisoformat(it["data"]) - hoje).days
            res.append({**it, "dias": dias, "rotulo": "Hoje" if dias == 0 else "Amanhã" if dias == 1 else f"Em {dias} dias"})
        return {"itens": res[:limite] if limite else res, "total": len(res)}
