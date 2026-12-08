import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nucleo import Base
from organizador.db.conexao import MIGRACOES, conectar
from organizador.servicos.semana_servico import nivel_carga
from organizador.utilitarios.datas import rotulo_prazo

H = "2026-12-02"  # quarta-feira; semana de 30/11 a 06/12


class TestPlanejador(Base):
    def antigo(self, titulo, status, desde, **k):
        t = self.s.criar(titulo, status=status, **k)
        self.s.r.atualizar(t, status_desde=desde)
        return t

    def sem(self):
        return self.ctx.semana.semana(date(2026, 12, 2), H)

    def test_status_desde(self):
        t = self.s.criar("A")
        self.assertTrue(self.s.r.obter(t)["status_desde"])
        self.s.r.atualizar(t, status_desde="2020-01-01 00:00:00")
        self.s.editar(t, titulo="B", status="a_fazer")  # mesmo status: não reinicia a contagem
        self.assertEqual(self.s.r.obter(t)["status_desde"], "2020-01-01 00:00:00")
        self.s.editar(t, status="em_andamento")  # mudou: reinicia
        self.assertNotEqual(self.s.r.obter(t)["status_desde"], "2020-01-01 00:00:00")

    def test_salvar_concluida_sem_mudar_status_preserva_data(self):
        t = self.s.criar("A", status="concluida")
        antes = self.s.r.obter(t)["concluida_em"]
        self.s.editar(t, status="concluida", titulo="A2")
        self.assertEqual(self.s.r.obter(t)["concluida_em"], antes)

    def test_paradas(self):
        self.antigo("af6", "a_fazer", "2026-11-26 10:00:00")
        self.antigo("af2", "a_fazer", "2026-11-30 10:00:00")
        self.antigo("ea8", "em_andamento", "2026-11-24 09:00:00")
        self.antigo("ea4", "em_andamento", "2026-11-28 09:00:00")
        self.antigo("feita", "concluida", "2026-11-01 00:00:00")
        self.s.lixeira(self.antigo("lixo", "a_fazer", "2026-11-01 00:00:00"))
        self.antigo("nova", "a_fazer", "2026-12-02 08:00:00")
        r = self.ctx.semana.paradas(H)
        self.assertEqual([(t["titulo"], t["dias_status"]) for t in r], [("ea8", 8), ("af6", 6)])

    def test_pendencias_anteriores(self):
        s = self.s
        s.criar("a", prazo="2026-11-29", prioridade="baixa")
        s.criar("b", prazo="2026-11-20", prioridade="media")
        s.criar("c", prazo="2026-11-29", prioridade="alta")
        s.criar("desta semana", prazo="2026-11-30")
        s.criar("feita", prazo="2026-11-15", status="concluida")
        s.criar("sem prazo")
        por_prio = self.ctx.semana.pendencias_anteriores(H, "prioridade")
        self.assertEqual([t["titulo"] for t in por_prio], ["c", "b", "a"])
        self.assertEqual([t["atraso"] for t in por_prio], [3, 12, 3])
        self.assertEqual([t["titulo"] for t in self.ctx.semana.pendencias_anteriores(H, "atraso")], ["b", "c", "a"])

    def test_reprogramar_preserva_original_sem_copia(self):
        t = self.s.criar("R", prazo="2026-11-20")
        self.s.editar(t, prazo="2026-12-03")
        self.s.editar(t, prazo="2026-12-04")
        r = self.s.r.obter(t)
        self.assertEqual((r["prazo"], r["prazo_original"]), ("2026-12-04", "2026-11-20"))
        self.assertEqual(self.sem()["total"], 1)
        self.assertEqual(len(self.s.listar()), 1)
        self.assertEqual(self.ctx.semana.pendencias_anteriores(H), [])  # saiu das pendências

    def test_prazos_da_semana_e_rotulos(self):
        s = self.s
        s.criar("amanha", prazo="2026-12-03", hora="08:00")
        s.criar("hoje", prazo=H)
        s.criar("sexta", prazo="2026-12-04", prioridade="alta")
        s.criar("vencida", prazo="2026-12-01")
        s.criar("feita", prazo="2026-12-03", status="concluida")
        s.criar("semprazo")
        s.criar("outra", prazo="2026-12-10")
        self.assertEqual([(t["titulo"], t["dias"]) for t in self.sem()["prazos"]],
                         [("hoje", 0), ("amanha", 1), ("sexta", 2)])
        self.assertEqual([rotulo_prazo(n) for n in (0, 1, 3)], ["Hoje", "Falta 1 dia", "Faltam 3 dias"])
        self.assertEqual(self.ctx.semana.semana(date(2026, 3, 2), H)["prazos"], [])  # semana vazia

    def test_carga(self):
        self.assertEqual([nivel_carga(n) for n in (0, 2, 3, 4, 5, 9)], ["baixa", "baixa", "media", "media", "alta", "alta"])
        for i in range(5):
            self.s.criar(f"t{i}", prazo="2026-12-01")
        r = self.sem()
        self.assertEqual((r["dias"][1]["carga"], r["dias"][0]["carga"]), ("alta", "baixa"))


class TestMigracao3(unittest.TestCase):
    def test_v2_para_v3_preserva_dados(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"
            c = sqlite3.connect(db)
            c.executescript("".join((MIGRACOES / f).read_text(encoding="utf-8")
                                    for f in ("001_inicial.sql", "002_hora_tarefa.sql")) + "PRAGMA user_version=2;")
            c.execute("INSERT INTO tarefa(titulo,prazo,hora,status) VALUES('Velha','2026-12-01','10:00','em_andamento')")
            c.commit()
            c.close()
            c = conectar(db)
            r = dict(c.execute("SELECT * FROM tarefa").fetchone())
            self.assertEqual((r["titulo"], r["hora"], r["status"]), ("Velha", "10:00", "em_andamento"))
            self.assertTrue(r["status_desde"])
            self.assertIsNone(r["prazo_original"])
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
            c.close()
            self.assertTrue((Path(d) / "t.db.pre-v2.bak").exists())


if __name__ == "__main__":
    unittest.main()
