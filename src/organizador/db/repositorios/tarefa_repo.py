from organizador.db.repositorios.base import Repo
from organizador.utilitarios.datas import agora


class TarefaRepo(Repo):
    tabela = "tarefa"
    colunas = ("titulo", "descricao", "observacoes", "prazo", "prioridade", "status", "categoria_id",
               "disciplina_id", "tarefa_pai_id", "tempo_estimado_min", "concluida_em", "deleted_at", "atualizado_em", "hora",
               "status_desde", "prazo_original", "tipo")

    def atualizar(self, id, **d):
        super().atualizar(id, atualizado_em=agora(), **d)

    def listar(self, status=None, abertas=False, prioridade=None, disciplina_id=None, categoria_id=None,
               prazo_ate=None, prazo_de=None, busca=None, lixeira=False, pai_id=None, incluir_subtarefas=False):
        w = ["deleted_at IS NOT NULL" if lixeira else "deleted_at IS NULL"]
        p = []
        for cond, v in (("status=?", status), ("prioridade=?", prioridade), ("disciplina_id=?", disciplina_id),
                        ("categoria_id=?", categoria_id), ("prazo<=?", prazo_ate), ("prazo>=?", prazo_de)):
            if v is not None:
                w.append(cond)
                p.append(v)
        if abertas:
            w.append("status IN ('a_fazer','em_andamento')")
        if busca:
            w.append("titulo LIKE ?")
            p.append(f"%{busca}%")
        if pai_id is not None:
            w.append("tarefa_pai_id=?")
            p.append(pai_id)
        elif not incluir_subtarefas:
            w.append("tarefa_pai_id IS NULL")
        q = (f"SELECT * FROM tarefa WHERE {' AND '.join(w)} ORDER BY prazo IS NULL, prazo, "
             "CASE prioridade WHEN 'alta' THEN 0 WHEN 'media' THEN 1 ELSE 2 END, id")
        return [dict(r) for r in self.c.execute(q, p)]
