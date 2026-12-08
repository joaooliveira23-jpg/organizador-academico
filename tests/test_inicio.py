import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nucleo import Base


def dia(n):
    return (date.today() + timedelta(days=n)).isoformat()


class TestInicio(Base):
    def test_vazio(self):
        d = self.ctx.inicio.dados()
        self.assertEqual((d["abertas"], d["atrasadas"], d["concluidas_7d"], d["hoje"], d["prazos"], d["disciplinas"]),
                         (0, 0, 0, [], [], []))
        self.assertIsNone(d["proximo"])
        self.assertEqual((d["semana"]["total"], d["semana"]["progresso"]), (0, 0))

    def test_cenario(self):
        s = self.s
        s.criar("T1", prazo=dia(0))
        s.criar("O1", prazo=dia(-1), prioridade="alta")
        s.criar("O2", prazo=dia(-3), prioridade="baixa")
        s.criar("EA", status="em_andamento")
        for n, nome in ((2, "F1"), (5, "F2"), (30, "F3")):
            s.criar(nome, prazo=dia(n))
        s.criar("C1", prazo=dia(0), status="concluida")
        s.criar("X", prazo=dia(1), status="cancelada")
        d = self.ctx.inicio.dados(limite_hoje=3)
        self.assertEqual((d["abertas"], d["atrasadas"], d["concluidas_7d"]), (7, 2, 1))
        self.assertEqual([t["titulo"] for t in d["hoje"]], ["O1", "T1", "O2"])  # atrasada alta, hoje, atrasada
        self.assertEqual(d["hoje_total"], 4)  # EA fica de fora pelo limite
        self.assertEqual(d["proximo"]["titulo"], "T1")
        self.assertEqual([(t["titulo"], t["dias"]) for t in d["prazos"]], [("F1", 2), ("F2", 5), ("F3", 30)])
        ids = [t["id"] for t in self.ctx.inicio.dados(limite_hoje=99)["hoje"]]
        self.assertEqual((len(ids), len(set(ids))), (4, 4))  # sem duplicatas
        self.assertGreaterEqual(d["semana"]["total"], 2)
        self.assertGreaterEqual(d["semana"]["concluidas"], 1)

    def test_concluir_atualiza_resumo(self):
        t = self.s.criar("Hoje", prazo=dia(0))
        self.assertEqual(self.ctx.inicio.dados()["abertas"], 1)
        self.s.concluir(t)
        d = self.ctx.inicio.dados()
        self.assertEqual((d["abertas"], d["concluidas_7d"], d["hoje"]), (0, 1, []))

    def test_disciplinas_ativas(self):
        self.ctx.disciplinas.criar(nome="Cálculo")
        self.ctx.disciplinas.criar(nome="Antiga", arquivada=1)
        self.assertEqual([x["nome"] for x in self.ctx.inicio.dados()["disciplinas"]], ["Cálculo"])


if __name__ == "__main__":
    unittest.main()
