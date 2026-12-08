import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from organizador.contexto import Contexto
from organizador.db.conexao import MIGRACOES, conectar
from organizador.servicos.cadastro_servico import CadastroErro, DependenciaErro, progresso

HOJE = "2026-06-10"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ctx = Contexto(Path(self.tmp.name) / "t.db")
        self.cad, self.t = self.ctx.cadastros, self.ctx.tarefas

    def tearDown(self):
        self.ctx.fechar()
        self.tmp.cleanup()

    def tarefa(self, disc, status="a_fazer", prazo=None, cat=None):
        i = self.t.criar(titulo="t", disciplina_id=disc, prazo=prazo, categoria_id=cat)
        if status != "a_fazer":
            self.t.editar(i, status=status)
        return i


class TestMigracao(unittest.TestCase):
    def test_preserva_ids_e_dados_e_cria_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "v.db"
            c = sqlite3.connect(p)
            c.executescript("".join((MIGRACOES / f).read_text(encoding="utf-8") for f in sorted(x.name for x in MIGRACOES.glob("00[1-7]*.sql")))
                            + "PRAGMA user_version=7;"
                            "INSERT INTO disciplina(id,nome,cor,periodo_letivo,professor) VALUES (5,'Cálculo','#112233','2026.1','Ana');"
                            "INSERT INTO categoria(id,nome,cor) VALUES (9,'Lista','#445566');"
                            "INSERT INTO tarefa(titulo,disciplina_id,categoria_id) VALUES ('x',5,9);")
            c.commit()
            c.close()
            c = conectar(p)
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
            self.assertTrue(Path(f"{p}.pre-v7.bak").exists())
            r = dict(c.execute("SELECT * FROM disciplina WHERE id=5").fetchone())
            self.assertEqual((r["nome"], r["cor"], r["periodo_letivo"], r["professor"]), ("Cálculo", "#112233", "2026.1", "Ana"))
            self.assertIsNone(r["codigo"])
            self.assertIsNone(r["icone"])
            self.assertEqual(c.execute("SELECT categoria_id, disciplina_id FROM tarefa").fetchone()[:], (9, 5))
            self.assertIsNone(dict(c.execute("SELECT * FROM categoria WHERE id=9").fetchone())["descricao"])
            self.assertEqual(c.execute("SELECT COUNT(*) FROM disciplina").fetchone()[0], 1)  # nada fictício criado
            c.close()


class TestDisciplinas(Base):
    def test_criar_editar_validacao(self):
        i = self.cad.criar_disciplina(nome="  Cálculo I ", periodo_letivo="2026.2", codigo="CAL101", icone="calculadora", cor="#22bdf2")
        d = self.ctx.disciplinas.obter(i)
        self.assertEqual((d["nome"], d["codigo"], d["icone"], d["cor"]), ("Cálculo I", "CAL101", "calculadora", "#22BDF2"))
        with self.assertRaises(CadastroErro):
            self.cad.criar_disciplina(nome="   ")
        with self.assertRaises(CadastroErro):
            self.cad.criar_disciplina(nome="cálculo i".upper().replace("Á", "á"))  # duplicado sem diferenciar caixa
        with self.assertRaises(CadastroErro):
            self.cad.criar_disciplina(nome="X", cor="azul")
        with self.assertRaises(CadastroErro):
            self.cad.criar_disciplina(nome="Y", icone="inexistente")
        self.cad.editar_disciplina(i, nome="Cálculo II", professor="  ", descricao="Limites")
        d = self.ctx.disciplinas.obter(i)
        self.assertEqual((d["id"], d["nome"], d["professor"], d["descricao"]), (i, "Cálculo II", None, "Limites"))
        self.cad.editar_disciplina(i, nome="Cálculo II")  # mesmo nome nela mesma não é duplicado
        j = self.cad.criar_disciplina(nome="Física")
        with self.assertRaises(CadastroErro):
            self.cad.editar_disciplina(j, nome="cálculo ii")

    def test_arquivar_preserva_tudo(self):
        i = self.cad.criar_disciplina(nome="A")
        tid = self.tarefa(i, prazo="2026-06-01")
        ev = self.ctx.conn.execute("INSERT INTO evento(titulo,data,disciplina_id) VALUES ('e','2026-06-02',?)", (i,)).lastrowid
        self.cad.arquivar(i)
        self.assertEqual([d["id"] for d in self.cad.listar_disciplinas("ativas")], [])
        self.assertEqual([d["id"] for d in self.cad.listar_disciplinas("arquivadas")], [i])
        self.assertEqual(len(self.cad.listar_disciplinas("todas")), 1)
        self.assertEqual(self.ctx.disciplinas.listar_ativas(), [])
        self.assertEqual(len(self.ctx.disciplinas.listar()), 1)  # histórico continua resolvendo
        t = self.t.r.obter(tid)
        self.assertEqual((t["disciplina_id"], t["status"]), (i, "a_fazer"))  # não conclui nem apaga
        self.assertEqual(self.ctx.conn.execute("SELECT disciplina_id FROM evento WHERE id=?", (ev,)).fetchone()[0], i)
        self.cad.reativar(i)
        self.assertEqual(len(self.cad.listar_disciplinas("ativas")), 1)

    def test_contagem_exclui_lixeira_e_subtarefas(self):
        i = self.cad.criar_disciplina(nome="A")
        a, b = self.tarefa(i), self.tarefa(i)
        self.t.lixeira(b)
        self.t.r.criar(titulo="sub", disciplina_id=i, tarefa_pai_id=a)
        self.assertEqual(self.cad.listar_disciplinas()[0]["n_tarefas"], 1)

    def test_resumo_ao_vivo(self):
        i = self.cad.criar_disciplina(nome="A")
        self.assertEqual(self.cad.resumo_disciplina(i, HOJE)["percentual"], None)  # sem tarefas: sem divisão por zero
        self.tarefa(i, "concluida")
        self.tarefa(i, "a_fazer", "2026-06-01")  # atrasada
        self.tarefa(i, "em_andamento", "2026-06-20")
        self.tarefa(i, "cancelada")
        lx = self.tarefa(i)
        self.t.lixeira(lx)
        r = self.cad.resumo_disciplina(i, HOJE)
        self.assertEqual((r["total"], r["concluidas"], r["pendentes"], r["atrasadas"], r["canceladas"], r["percentual"]), (4, 1, 2, 1, 1, 33))
        t = self.tarefa(i, "concluida")  # muda sozinho conforme as tarefas reais
        self.assertEqual(self.cad.resumo_disciplina(i, HOJE)["percentual"], 50)
        self.t.excluir_definitivo(t)
        self.assertEqual(self.cad.resumo_disciplina(i, HOJE)["percentual"], 33)

    def test_progresso_puro(self):
        self.assertEqual(progresso([], HOJE)["percentual"], None)
        self.assertEqual(progresso([{"status": "cancelada", "prazo": None}], HOJE)["percentual"], None)
        self.assertEqual(progresso([{"status": "concluida", "prazo": "2020-01-01"}], HOJE)["atrasadas"], 0)  # concluída não atrasa
        self.assertEqual(progresso([{"status": "concluida", "prazo": None}], HOJE)["percentual"], 100)

    def test_categorias_relacionadas(self):
        i, j = self.cad.criar_disciplina(nome="A"), self.cad.criar_disciplina(nome="B")
        c1, c2, c3 = (self.cad.criar_categoria(nome=n) for n in ("Lista", "Prova", "Vazia"))
        self.tarefa(i, cat=c1)
        self.tarefa(i, cat=c1)
        self.tarefa(i, cat=c2)
        self.tarefa(j, cat=c2)
        lx = self.tarefa(i, cat=c3)
        self.t.lixeira(lx)
        self.tarefa(i)  # sem categoria
        r = self.cad.categorias_da_disciplina(i)
        self.assertEqual([(c["nome"], c["n_tarefas"]) for c in r], [("Lista", 2), ("Prova", 1)])
        self.assertEqual(self.cad.categorias_da_disciplina(self.cad.criar_disciplina(nome="C")), [])

    def test_remocao_segura(self):
        livre = self.cad.criar_disciplina(nome="Livre")
        self.cad.remover_disciplina(livre)
        self.assertIsNone(self.ctx.disciplinas.obter(livre))
        i = self.cad.criar_disciplina(nome="Com vínculos")
        tid = self.tarefa(i)
        self.ctx.conn.execute("INSERT INTO evento(titulo,data,disciplina_id) VALUES ('e','2026-06-02',?)", (i,))
        self.ctx.conn.execute("INSERT INTO sessao_foco(tarefa_titulo,disciplina_id,estado,data,inicio,duracao_planejada_s,tempo_focado_s) "
                              "VALUES ('s',?,'completed','2026-06-02','2026-06-02 10:00',1500,1500)", (i,))
        self.ctx.conn.commit()
        with self.assertRaises(DependenciaErro) as e:
            self.cad.remover_disciplina(i)
        self.assertEqual((e.exception.dep["tarefas"], e.exception.dep["eventos"], e.exception.dep["sessoes"]), (1, 1, 1))
        self.assertIsNotNone(self.ctx.disciplinas.obter(i))  # nada mudou
        self.cad.remover_disciplina(i, desvincular=True)  # confirmação explícita
        self.assertIsNone(self.ctx.disciplinas.obter(i))
        self.assertIsNone(self.t.r.obter(tid)["disciplina_id"])  # tarefa continua existindo
        self.assertEqual(self.ctx.conn.execute("SELECT COUNT(*) FROM evento").fetchone()[0], 1)
        s = self.ctx.conn.execute("SELECT disciplina_id, disciplina_nome, tempo_focado_s FROM sessao_foco").fetchone()
        self.assertEqual((s[0], s[1], s[2]), (None, "Com vínculos", 1500))  # histórico mantém o nome

    def test_lixeira_conta_como_vinculo(self):
        i = self.cad.criar_disciplina(nome="A")
        self.t.lixeira(self.tarefa(i))
        with self.assertRaises(DependenciaErro):
            self.cad.remover_disciplina(i)


class TestCategorias(Base):
    def test_crud_e_unicidade(self):
        c = self.cad.criar_categoria(nome="Lista", cor="#22c55e", icone="documento", descricao="Exercícios")
        r = self.ctx.categorias.obter(c)
        self.assertEqual((r["cor"], r["icone"], r["descricao"]), ("#22C55E", "documento", "Exercícios"))
        with self.assertRaises(CadastroErro):
            self.cad.criar_categoria(nome="lista")
        self.cad.editar_categoria(c, nome="Listas")
        self.assertEqual(self.ctx.categorias.obter(c)["nome"], "Listas")

    def test_remover_categoria_mantem_tarefas(self):
        d = self.cad.criar_disciplina(nome="A")
        c = self.cad.criar_categoria(nome="Lista")
        tid = self.tarefa(d, cat=c)
        self.assertEqual(self.cad.dependencias_categoria(c)["tarefas"], 1)
        self.cad.remover_categoria(c)
        t = self.t.r.obter(tid)
        self.assertEqual((t["categoria_id"], t["disciplina_id"]), (None, d))

    def test_categoria_de_tarefa_separada_da_de_evento(self):
        antes = self.ctx.conn.execute("SELECT COUNT(*) FROM categoria_evento").fetchone()[0]
        self.cad.criar_categoria(nome="Prova")  # mesmo nome de um tipo do Calendário: coexistem sem unificar
        self.assertEqual(self.ctx.conn.execute("SELECT COUNT(*) FROM categoria_evento").fetchone()[0], antes)

    def test_base_estatisticas(self):
        d = self.cad.criar_disciplina(nome="A", periodo_letivo="2026.2")
        c = self.cad.criar_categoria(nome="Lista")
        self.tarefa(d, "concluida", cat=c)
        self.tarefa(d, "a_fazer")
        self.ctx.conn.execute("INSERT INTO sessao_foco(tarefa_titulo,disciplina_id,estado,data,inicio,duracao_planejada_s,tempo_focado_s) "
                              "VALUES ('s',?,'completed','2026-06-02','2026-06-02 10:00',1500,900)", (d,))
        r = self.cad.base_estatisticas(HOJE)[0]
        self.assertEqual((r["semestre"], r["concluidas"], r["pendentes"], r["tempo_focado_s"], r["categorias"]), ("2026.2", 1, 1, 900, {"Lista": 1}))

    def test_evento_emitido(self):
        visto = []
        self.ctx.eventos.ouvir("cadastro_alterado", lambda e, d: visto.append(d["tipo"]))
        i = self.cad.criar_disciplina(nome="A")
        self.cad.arquivar(i)
        self.cad.criar_categoria(nome="B")
        self.assertEqual(visto, ["disciplina", "disciplina", "categoria"])


if __name__ == "__main__":
    unittest.main()
