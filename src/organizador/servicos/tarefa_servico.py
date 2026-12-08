import re
from datetime import date, timedelta

from organizador.utilitarios.datas import agora, hoje as hoje_iso

STATUS = ("a_fazer", "em_andamento", "concluida", "cancelada")
PRIORIDADES = ("alta", "media", "baixa")
_COPIAVEIS = ("descricao", "observacoes", "prazo", "prioridade", "categoria_id", "disciplina_id", "tempo_estimado_min", "hora", "tipo")
TIPO_PADRAO = "tarefa"  # tipo comum; os demais são chaves de categoria_evento (prova, entrega, reuniao...)


class TarefaServico:
    def __init__(self, repo, eventos=None):
        self.r, self.ev = repo, eventos

    def _emite(self, tipo, id):
        if self.ev:
            self.ev.emitir("tarefa_alterada", tipo=tipo, id=id)

    def _tipo_valido(self, tipo) -> bool:
        return tipo == TIPO_PADRAO or bool(self.r.c.execute("SELECT 1 FROM categoria_evento WHERE chave=?", (tipo,)).fetchone())

    def _validar(self, d):
        if "tipo" in d and not self._tipo_valido(d["tipo"]):
            raise ValueError("Tipo (categoria) inválido.")
        if "titulo" in d:
            d["titulo"] = (d["titulo"] or "").strip()
            if not d["titulo"]:
                raise ValueError("O título é obrigatório.")
        if d.get("status", "a_fazer") not in STATUS:
            raise ValueError("Status inválido.")
        if d.get("prioridade", "media") not in PRIORIDADES:
            raise ValueError("Prioridade inválida.")
        h = d.get("hora")
        if h and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", h):
            raise ValueError("Horário inválido (use HH:MM).")

    def criar(self, titulo, **d) -> int:
        d["titulo"] = titulo
        self._validar(d)
        d["status_desde"] = agora()
        if d.get("status") == "concluida":
            d["concluida_em"] = agora()
        id = self.r.criar(**d)
        self._emite("criada", id)
        return id

    def editar(self, id, **d):
        self._validar(d)
        t = self.r.obter(id)
        if t and "status" in d and d["status"] != t["status"]:  # só quando o status de fato muda
            d["status_desde"] = agora()
            d["concluida_em"] = agora() if d["status"] == "concluida" else None
        if t and t["prazo"] and d.get("prazo", t["prazo"]) != t["prazo"] and not t["prazo_original"]:
            d["prazo_original"] = t["prazo"]  # guarda o primeiro prazo ao reprogramar
        antes = t["status"] if t else None
        self.r.atualizar(id, **d)
        novo = d.get("status", antes)
        self._emite("concluida" if novo == "concluida" and antes != "concluida"
                    else "reaberta" if antes == "concluida" and novo != "concluida" else "editada", id)

    def alterar_tipo(self, id, tipo):
        """Reclassifica a tarefa (reversível). Altera só o campo `tipo` do registro original: ID, status, prazo,
        disciplina, sessões de foco e presença na Minha Semana não mudam."""
        if not self.r.obter(id):
            raise ValueError("Tarefa não encontrada.")
        self.editar(id, tipo=tipo)

    def concluir(self, id):
        self.editar(id, status="concluida")

    def reabrir(self, id):
        self.editar(id, status="a_fazer")

    def adiar(self, id, dias=1):
        t = self.r.obter(id)
        base = date.fromisoformat(t["prazo"]) if t["prazo"] else date.today()
        self.editar(id, prazo=(base + timedelta(days=dias)).isoformat())

    def duplicar(self, id) -> int:
        t = self.r.obter(id)
        novo = self.r.criar(titulo=t["titulo"] + " (cópia)", status_desde=agora(), **{k: t[k] for k in _COPIAVEIS})
        self._emite("criada", novo)
        return novo

    def lixeira(self, id):
        for i in [id] + [s["id"] for s in self.r.listar(pai_id=id)]:
            self.r.atualizar(i, deleted_at=agora())
        self._emite("excluida", id)

    def restaurar(self, id):
        for i in [id] + [s["id"] for s in self.r.listar(pai_id=id, lixeira=True)]:
            self.r.atualizar(i, deleted_at=None)
        self._emite("restaurada", id)

    def excluir_definitivo(self, id):
        self.r.excluir(id)
        self._emite("excluida", id)

    def listar(self, **filtros):
        return self.r.listar(**filtros)

    def resumo(self, hoje=None) -> dict:
        hoje = hoje or hoje_iso()
        limite = (date.fromisoformat(hoje) + timedelta(days=7)).isoformat()
        corte = (date.fromisoformat(hoje) - timedelta(days=6)).isoformat()
        ab = self.r.listar(abertas=True)
        feitas = [t for t in self.r.listar(status="concluida") if (t["concluida_em"] or "")[:10] >= corte]
        return {
            "hoje": [t for t in ab if t["prazo"] == hoje],
            "atrasadas": [t for t in ab if t["prazo"] and t["prazo"] < hoje],
            "proximas": [t for t in ab if t["prazo"] and hoje < t["prazo"] <= limite],
            "em_andamento": [t for t in ab if t["status"] == "em_andamento"],
            "sem_prazo": len([t for t in ab if not t["prazo"]]),
            "concluidas_semana": len(feitas),
        }
