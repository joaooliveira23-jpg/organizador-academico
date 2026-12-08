from organizador.db.repositorios.base import Repo


class _Lista(Repo):
    def listar(self):
        """Todos os registros (inclusive disciplinas arquivadas): o histórico precisa resolver nomes e cores."""
        return [dict(r) for r in self.c.execute(f"SELECT * FROM {self.tabela} ORDER BY nome COLLATE NOCASE")]


class DisciplinaRepo(_Lista):
    tabela = "disciplina"
    colunas = ("nome", "professor", "descricao", "cor", "periodo_letivo", "arquivada", "codigo", "icone")

    def listar_ativas(self):
        """Para seletores de NOVOS itens (tarefa, evento, estudo): disciplinas arquivadas não são oferecidas."""
        return [d for d in self.listar() if not d["arquivada"]]


class CategoriaRepo(_Lista):
    tabela = "categoria"
    colunas = ("nome", "cor", "descricao", "icone")
