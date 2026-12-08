"""Disciplinas e categorias de TAREFA (tabela `categoria`; não confundir com `categoria_evento`, do Calendário).
Regras: nada é apagado em silêncio; arquivar preserva tudo; remover exige confirmação quando há vínculos; o progresso é
sempre calculado a partir das tarefas reais (fora da lixeira) e nunca gravado."""
import re
import sqlite3

ICONES_DISCIPLINA = ("livro", "calculadora", "computador", "codigo", "grafico", "camadas", "formatura", "documento",
                     "ciencia", "engenharia")
ICONES_CATEGORIA = ICONES_DISCIPLINA + ("etiqueta", "estrela", "relogio")
ABERTAS = ("a_fazer", "em_andamento")
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


class CadastroErro(ValueError):
    """Dados inválidos (nome vazio/duplicado, cor ruim...). A mensagem já é própria para mostrar ao usuário."""


class DependenciaErro(Exception):
    """Remoção bloqueada por vínculos. `dep` traz as contagens; a tela explica e oferece arquivar."""

    def __init__(self, dep):
        super().__init__("Há itens vinculados.")
        self.dep = dep


def progresso(tarefas, hoje):
    """Resumo de uma lista de tarefas REAIS (sem lixeira). Atrasadas são subconjunto de pendentes. O percentual usa só
    concluídas + pendentes (canceladas não contam a favor nem contra) e é None quando não há base — sem dividir por zero."""
    conc = sum(t["status"] == "concluida" for t in tarefas)
    pend = sum(t["status"] in ABERTAS for t in tarefas)
    atr = sum(t["status"] in ABERTAS and bool(t["prazo"]) and t["prazo"] < hoje for t in tarefas)
    base = conc + pend
    return {"total": len(tarefas), "concluidas": conc, "pendentes": pend, "atrasadas": atr,
            "canceladas": len(tarefas) - base, "percentual": round(100 * conc / base) if base else None}


def cor_valida(cor):
    return bool(cor) and bool(_HEX.match(cor))


class CadastroServico:
    def __init__(self, conn, disciplinas, categorias, eventos=None):
        self.c, self.d, self.k, self.ev = conn, disciplinas, categorias, eventos

    def _emite(self, tipo, id):
        if self.ev:
            self.ev.emitir("cadastro_alterado", tipo=tipo, id=id)

    # ---------------- validação ----------------
    def _validar(self, tabela, dados, id=None, icones=()):
        d = dict(dados)
        if "nome" in d or id is None:
            nome = (d.get("nome") or "").strip()
            if not nome:
                raise CadastroErro("Informe o nome.")
            dup = self.c.execute(f"SELECT id FROM {tabela} WHERE nome=? COLLATE NOCASE AND id IS NOT ?", (nome, id)).fetchone()
            if dup:
                raise CadastroErro("Já existe um item com esse nome.")
            d["nome"] = nome
        if d.get("cor") is not None and not cor_valida(d["cor"]):
            raise CadastroErro("Cor inválida. Use o formato #RRGGBB.")
        if "cor" in d and d["cor"]:
            d["cor"] = d["cor"].upper()
        if d.get("icone") and d["icone"] not in icones:
            raise CadastroErro("Ícone desconhecido.")
        for k in ("codigo", "professor", "periodo_letivo", "descricao", "icone"):
            if k in d:
                d[k] = (d[k] or "").strip() or None
        return d

    # ---------------- disciplinas ----------------
    def listar_disciplinas(self, estado="ativas"):
        """Disciplinas com `n_tarefas` (tarefas principais fora da lixeira). estado: ativas | arquivadas | todas."""
        cont = dict(self.c.execute("SELECT disciplina_id, COUNT(*) FROM tarefa WHERE deleted_at IS NULL AND tarefa_pai_id IS NULL "
                                   "AND disciplina_id IS NOT NULL GROUP BY disciplina_id").fetchall())
        out = []
        for d in self.d.listar():
            if estado == "ativas" and d["arquivada"] or estado == "arquivadas" and not d["arquivada"]:
                continue
            d["n_tarefas"] = cont.get(d["id"], 0)
            out.append(d)
        return out

    def criar_disciplina(self, **dados):
        d = self._validar("disciplina", dados, None, ICONES_DISCIPLINA)
        d.setdefault("cor", "#22BDF2")
        d["arquivada"] = 0
        i = self.d.criar(**d)
        self._emite("disciplina", i)
        return i

    def editar_disciplina(self, id, **dados):
        if not self.d.obter(id):
            raise CadastroErro("Disciplina não encontrada.")
        d = self._validar("disciplina", {k: v for k, v in dados.items() if k != "arquivada"}, id, ICONES_DISCIPLINA)
        self.d.atualizar(id, **d)
        self._emite("disciplina", id)

    def arquivar(self, id):
        """Só marca como arquivada: tarefas, eventos, sessões e vínculos ficam exatamente como estão."""
        self.d.atualizar(id, arquivada=1)
        self._emite("disciplina", id)

    def reativar(self, id):
        self.d.atualizar(id, arquivada=0)
        self._emite("disciplina", id)

    def dependencias_disciplina(self, id):
        q = lambda s: self.c.execute(s, (id,)).fetchone()[0]
        return {"tarefas": q("SELECT COUNT(*) FROM tarefa WHERE disciplina_id=? AND deleted_at IS NULL"),
                "pendentes": q("SELECT COUNT(*) FROM tarefa WHERE disciplina_id=? AND deleted_at IS NULL AND status IN ('a_fazer','em_andamento')"),
                "lixeira": q("SELECT COUNT(*) FROM tarefa WHERE disciplina_id=? AND deleted_at IS NOT NULL"),
                "eventos": q("SELECT COUNT(*) FROM evento WHERE disciplina_id=?"),
                "sessoes": q("SELECT COUNT(*) FROM sessao_foco WHERE disciplina_id=?")}

    @staticmethod
    def tem_vinculos(dep):
        return any(dep[k] for k in ("tarefas", "lixeira", "eventos", "sessoes"))

    def remover_disciplina(self, id, desvincular=False):
        """Sem vínculos: remove. Com vínculos: levanta DependenciaErro (a tela sugere arquivar). Só com `desvincular=True`
        (confirmação explícita) remove a disciplina; tarefas/eventos/sessões NUNCA são apagados — só perdem o vínculo, e
        as sessões mantêm o nome da disciplina gravado no histórico."""
        d = self.d.obter(id)
        if not d:
            return
        dep = self.dependencias_disciplina(id)
        if self.tem_vinculos(dep) and not desvincular:
            raise DependenciaErro(dep)
        self.c.execute("UPDATE sessao_foco SET disciplina_nome=COALESCE(disciplina_nome,?) WHERE disciplina_id=?", (d["nome"], id))
        self.d.excluir(id)  # ON DELETE SET NULL desvincula tarefas, eventos e sessões
        self._emite("disciplina", id)
        return dep

    def resumo_disciplina(self, id, hoje):
        ts = [dict(r) for r in self.c.execute("SELECT status, prazo FROM tarefa WHERE disciplina_id=? AND deleted_at IS NULL "
                                              "AND tarefa_pai_id IS NULL", (id,))]
        return progresso(ts, hoje)

    def categorias_da_disciplina(self, id):
        """Categorias realmente usadas por tarefas da disciplina, com a contagem (sem lixeira)."""
        return [dict(r) for r in self.c.execute(
            "SELECT c.*, COUNT(t.id) AS n_tarefas FROM tarefa t JOIN categoria c ON c.id=t.categoria_id "
            "WHERE t.disciplina_id=? AND t.deleted_at IS NULL AND t.tarefa_pai_id IS NULL "
            "GROUP BY c.id ORDER BY n_tarefas DESC, c.nome COLLATE NOCASE", (id,))]

    # ---------------- categorias de tarefa ----------------
    def listar_categorias(self):
        cont = dict(self.c.execute("SELECT categoria_id, COUNT(*) FROM tarefa WHERE deleted_at IS NULL AND tarefa_pai_id IS NULL "
                                   "AND categoria_id IS NOT NULL GROUP BY categoria_id").fetchall())
        out = self.k.listar()
        for c in out:
            c["n_tarefas"] = cont.get(c["id"], 0)
        return out

    def criar_categoria(self, **dados):
        d = self._validar("categoria", dados, None, ICONES_CATEGORIA)
        d.setdefault("cor", "#22BDF2")
        i = self.k.criar(**d)
        self._emite("categoria", i)
        return i

    def editar_categoria(self, id, **dados):
        if not self.k.obter(id):
            raise CadastroErro("Categoria não encontrada.")
        self.k.atualizar(id, **self._validar("categoria", dados, id, ICONES_CATEGORIA))
        self._emite("categoria", id)

    def dependencias_categoria(self, id):
        q = lambda s: self.c.execute(s, (id,)).fetchone()[0]
        return {"tarefas": q("SELECT COUNT(*) FROM tarefa WHERE categoria_id=? AND deleted_at IS NULL"),
                "lixeira": q("SELECT COUNT(*) FROM tarefa WHERE categoria_id=? AND deleted_at IS NOT NULL")}

    def remover_categoria(self, id):
        """Remove só a categoria: as tarefas continuam existindo, apenas ficam sem categoria. A tela confirma antes."""
        dep = self.dependencias_categoria(id)
        self.k.excluir(id)
        self._emite("categoria", id)
        return dep

    # ---------------- base para a futura aba Estatísticas (não implementada) ----------------
    def base_estatisticas(self, hoje):
        """Uma linha por disciplina com semestre, tarefas por situação, tempo focado e tarefas por categoria. Fonte única:
        as mesmas tabelas da tela; nada é copiado ou armazenado."""
        out = []
        foco = dict(self.c.execute("SELECT disciplina_id, COALESCE(SUM(tempo_focado_s),0) FROM sessao_foco WHERE tipo='foco' "
                                   "AND disciplina_id IS NOT NULL GROUP BY disciplina_id").fetchall())
        for d in self.d.listar():
            r = self.resumo_disciplina(d["id"], hoje)
            r.update(disciplina_id=d["id"], nome=d["nome"], semestre=d["periodo_letivo"], arquivada=bool(d["arquivada"]),
                     tempo_focado_s=foco.get(d["id"], 0),
                     categorias={c["nome"]: c["n_tarefas"] for c in self.categorias_da_disciplina(d["id"])})
            out.append(r)
        return out
