import sqlite3
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from organizador.db.conexao import MIGRACOES, conectar
from test_nucleo import Base

H = "2026-12-02"  # quarta-feira; semana = 30/11 a 06/12


class TestSemana(Base):
    def setUp(self):
        super().setUp()
        s = self.s
        s.criar("A", prazo="2026-11-30", hora="09:00", status="concluida")
        s.criar("B", prazo="2026-11-30", hora="14:00")
        s.criar("Sem hora", prazo="2026-11-30")
        self.c = s.criar("C", prazo="2026-12-01")
        s.criar("D", prazo="2026-12-02")
        self.e = s.criar("E", prazo="2026-12-06", status="concluida")
        s.criar("fora", prazo="2026-12-07")
        s.criar("cancelada", prazo="2026-12-01", status="cancelada")
        s.lixeira(s.criar("lixo", prazo="2026-12-03"))
        s.criar("sem prazo")

    def sem(self, ref=date(2026, 12, 2)):
        return self.ctx.semana.semana(ref, H)

    def test_limites_segunda_a_domingo(self):
        for ref in (date(2026, 12, 2), date(2026, 11, 30), date(2026, 12, 6)):
            r = self.sem(ref)
            self.assertEqual((r["inicio"], r["fim"]), ("2026-11-30", "2026-12-06"))

    def test_indicadores_e_agrupamento(self):
        r = self.sem()
        self.assertEqual((r["total"], r["concluidas"], r["pendentes"], r["atrasadas"], r["progresso"]), (6, 2, 4, 3, 33))
        self.assertEqual([t["titulo"] for t in r["dias"][0]["tarefas"]], ["A", "B", "Sem hora"])
        self.assertEqual([d["total"] for d in r["dias"]], [3, 1, 1, 0, 0, 0, 1])
        self.assertEqual(r["dias"][0]["concluidas"], 1)

    def test_concluir_reabrir_e_mover_atualizam(self):
        self.s.reabrir(self.e)
        self.assertEqual(self.sem()["concluidas"], 1)
        self.s.concluir(self.c)
        self.assertEqual(self.sem()["concluidas"], 2)
        self.s.editar(self.c, prazo="2026-12-08")
        self.assertEqual(self.sem()["total"], 5)
        self.assertEqual(self.sem(date(2026, 12, 9))["total"], 2)  # "fora" + C

    def test_semana_vazia(self):
        r = self.sem(date(2026, 3, 2))
        self.assertEqual((r["total"], r["progresso"], r["atrasadas"]), (0, 0, 0))

    def test_proximos_prazos_e_hora_invalida(self):
        self.assertEqual([t["titulo"] for t in self.ctx.semana.proximos_prazos(H)], ["D", "fora"])
        with self.assertRaises(ValueError):
            self.s.criar("x", hora="25:99")


class TestMigracao(unittest.TestCase):
    def test_dados_preservados_na_atualizacao(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"
            c = sqlite3.connect(db)
            c.executescript((MIGRACOES / "001_inicial.sql").read_text(encoding="utf-8") + "PRAGMA user_version=1;")
            c.execute("INSERT INTO tarefa(titulo, prazo) VALUES('Antiga','2026-12-01')")
            c.commit()
            c.close()
            c = conectar(db)
            self.assertEqual(c.execute("SELECT titulo, hora FROM tarefa").fetchone()[:], ("Antiga", None))
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
            c.close()
            self.assertTrue((Path(d) / "t.db.pre-v1.bak").exists())


if __name__ == "__main__":
    unittest.main()
