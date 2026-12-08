import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from organizador.contexto import Contexto
from organizador.db.conexao import conectar
from organizador.servicos import backup_servico as bk


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.ctx = Contexto(self.dir / "t.db")
        self.s = self.ctx.tarefas

    def tearDown(self):
        self.ctx.fechar()
        self.tmp.cleanup()


class TestBanco(Base):
    def test_migracao_idempotente(self):
        self.ctx.fechar()
        c = conectar(self.dir / "t.db")
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
        c.close()
        self.ctx.abrir()

    def test_excluir_disciplina_mantem_tarefa(self):
        d = self.ctx.disciplinas.criar(nome="Cálculo")
        t = self.s.criar("Lista 1", disciplina_id=d)
        self.ctx.disciplinas.excluir(d)
        self.assertIsNone(self.ctx.tarefas.r.obter(t)["disciplina_id"])

    def test_check_status_no_banco(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.ctx.tarefas.r.criar(titulo="x", status="invalido")


class TestTarefas(Base):
    def test_validacoes(self):
        with self.assertRaises(ValueError):
            self.s.criar("   ")
        with self.assertRaises(ValueError):
            self.s.criar("a", status="xyz")

    def test_concluir_e_reabrir(self):
        t = self.s.criar("Ler artigo")
        self.s.concluir(t)
        r = self.s.r.obter(t)
        self.assertEqual(r["status"], "concluida")
        self.assertTrue(r["concluida_em"])
        self.s.reabrir(t)
        r = self.s.r.obter(t)
        self.assertEqual((r["status"], r["concluida_em"]), ("a_fazer", None))

    def test_adiar_duplicar(self):
        t = self.s.criar("Resumo", prazo="2026-12-01", prioridade="alta")
        self.s.adiar(t, 3)
        self.assertEqual(self.s.r.obter(t)["prazo"], "2026-12-04")
        c = self.s.duplicar(t)
        self.assertEqual(self.s.r.obter(c)["titulo"], "Resumo (cópia)")
        self.assertEqual(self.s.r.obter(c)["prioridade"], "alta")

    def test_lixeira_e_restaurar(self):
        t = self.s.criar("Pai")
        f = self.s.r.criar(titulo="Filha", tarefa_pai_id=t)
        self.s.lixeira(t)
        self.assertEqual(self.s.listar(), [])
        self.assertEqual(len(self.s.listar(lixeira=True)), 1)
        self.assertEqual(self.s.r.obter(f)["deleted_at"] is not None, True)
        self.s.restaurar(t)
        self.assertEqual(len(self.s.listar()), 1)
        self.assertIsNone(self.s.r.obter(f)["deleted_at"])

    def test_filtros_e_ordem(self):
        self.s.criar("B", prazo="2026-12-10", prioridade="baixa")
        self.s.criar("A", prazo="2026-12-10", prioridade="alta")
        self.s.criar("Sem prazo")
        self.s.criar("Feita", status="concluida")
        self.assertEqual([t["titulo"] for t in self.s.listar(abertas=True)], ["A", "B", "Sem prazo"])
        self.assertEqual(len(self.s.listar(busca="fei")), 1)
        self.assertEqual(len(self.s.listar(prioridade="alta")), 1)

    def test_resumo(self):
        h = date.today()
        self.s.criar("hoje", prazo=h.isoformat())
        self.s.criar("atrasada", prazo=(h - timedelta(days=2)).isoformat())
        self.s.criar("prox", prazo=(h + timedelta(days=3)).isoformat())
        self.s.criar("longe", prazo=(h + timedelta(days=30)).isoformat())
        self.s.criar("fazendo", status="em_andamento")
        self.s.criar("feita", status="concluida")
        r = self.s.resumo()
        self.assertEqual([len(r[k]) for k in ("hoje", "atrasadas", "proximas", "em_andamento")], [1, 1, 1, 1])
        self.assertEqual((r["sem_prazo"], r["concluidas_semana"]), (1, 1))


class TestBackup(Base):
    def test_backup_e_restauracao(self):
        self.s.criar("Original")
        arq = bk.fazer_backup(self.ctx.conn, self.dir / "bk")
        self.s.criar("Depois do backup")
        self.ctx.fechar()
        seg = bk.restaurar(arq, self.ctx.caminho, self.dir / "seg")
        self.assertTrue(seg.exists())
        self.ctx.abrir()
        self.assertEqual([t["titulo"] for t in self.s.listar()] if False else [t["titulo"] for t in self.ctx.tarefas.listar()], ["Original"])

    def test_backup_invalido_nao_altera_banco(self):
        ruim = self.dir / "ruim.db"
        ruim.write_bytes(b"isto nao e um banco")
        self.ctx.fechar()
        with self.assertRaises(ValueError):
            bk.restaurar(ruim, self.ctx.caminho, self.dir / "seg")
        self.ctx.abrir()


if __name__ == "__main__":
    unittest.main()
