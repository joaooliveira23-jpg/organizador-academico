import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_foco import Relogio
from test_nucleo import Base
from organizador.ui.tema import calendario_visual as V
from organizador.ui.tema.paleta import P


class TestVisual(unittest.TestCase):
    def test_paleta_pedida(self):
        # fundo, célula, borda e destaque vêm da paleta única do app (tema/paleta.py)
        self.assertEqual(V.CAL["fundo"], P["fundo"])
        self.assertEqual((V.CAL["celula"], V.CAL["borda"], V.CAL["destaque"], V.CAL["texto"]), (P["painel"], P["borda"], P["acao"], P["tx"]))
        self.assertEqual(V.estilo("tarefa")[:2], ("#22C55E", "#123C2C"))
        self.assertEqual(V.estilo("prova")[:2], ("#3B9FF3", "#123957"))
        self.assertEqual(V.estilo("outro")[:2], ("#F59E0B", "#45351E"))
        self.assertEqual(len(V.CATEGORIAS), 9)

    def test_categoria_desconhecida_usa_cor_do_banco(self):
        cor, fundo, _ = V.estilo("nova", "#123456")
        self.assertEqual(cor, "#123456")
        self.assertRegex(fundo, r"^#[0-9a-f]{6}$")

    def test_capacidade_cresce_com_a_altura_e_nunca_e_negativa(self):
        caps = [V.capacidade(h) for h in (0, 40, 60, 90, 120, 200)]
        self.assertEqual(caps, sorted(caps))
        self.assertEqual(caps[0], 0)
        self.assertGreaterEqual(V.capacidade(200), 5)

    def test_distribuir_reserva_uma_linha_para_o_mais(self):
        self.assertEqual(V.distribuir(2, 3), (2, 0))
        self.assertEqual(V.distribuir(3, 3), (3, 0))
        self.assertEqual(V.distribuir(5, 3), (2, 3))  # 2 etiquetas + '+3 outros itens'
        self.assertEqual(V.distribuir(5, 1), (0, 5))
        self.assertEqual(V.distribuir(5, 0), (0, 5))
        self.assertEqual(V.texto_mais(1), "+1 outro item")
        self.assertEqual(V.texto_mais(3), "+3 outros itens")

    def test_rotulo_dos_dias_de_outros_meses(self):
        self.assertEqual(V.rotulo_dia({"data": "2026-11-30", "dia": 30, "no_mes": False}), "30 nov")
        self.assertEqual(V.rotulo_dia({"data": "2027-01-01", "dia": 1, "no_mes": False}), "1 jan")
        self.assertEqual(V.rotulo_dia({"data": "2026-12-05", "dia": 5, "no_mes": True}), "5")


class TestServicoCalendarioVisual(Base):
    def setUp(self):
        super().setUp()
        self.cal = self.ctx.calendario
        self.cal.agora = Relogio(datetime(2026, 12, 2, 10))
        self.d = self.ctx.disciplinas.criar(nome="Cálculo")
        self.t = self.s.criar("Finalizar relatório", prazo="2026-12-04", disciplina_id=self.d)
        self.e = self.cal.criar_evento("Prova de Cálculo I", "2026-12-04", "prova", local="Sala 3")
        self.cal.criar_evento("Natal", "2026-12-25", "feriado")

    def test_mes_traz_itens_reais_com_id_original(self):
        sem = self.cal.mes(2026, 12)["semanas"]
        self.assertEqual((len(sem), len(sem[0])), (5, 7))
        self.assertEqual(sem[0][0]["data"], "2026-11-30")  # semana começa na segunda
        d4 = next(d for sem_ in sem for d in sem_ if d["data"] == "2026-12-04")
        self.assertEqual(sorted((i["origem"], i["id"]) for i in d4["itens"]), sorted([("tarefa", self.t), ("evento", self.e)]))
        self.assertEqual(d4["total"], len(d4["itens"]))

    def test_meses_com_quatro_cinco_e_seis_semanas(self):
        n = lambda a, m: len(self.cal.mes(a, m)["semanas"])
        self.assertEqual((n(2027, 2), n(2026, 12), n(2026, 8)), (4, 5, 6))

    def test_busca_filtra_por_nome_local_e_disciplina(self):
        titulos = lambda **k: sorted(i["titulo"] for i in self.cal.itens_periodo("2026-12-01", "2026-12-31", **k))
        self.assertEqual(titulos(busca="relat"), ["Finalizar relatório"])
        self.assertEqual(titulos(busca="  SALA 3 "), ["Prova de Cálculo I"])
        self.assertEqual(len(titulos(busca="cálculo")), 2)  # disciplina da tarefa + nome da prova
        self.assertEqual(titulos(busca="xyz"), [])
        self.assertEqual(len(titulos(busca="")), 3)
        self.assertEqual(len(self.cal.dia("2026-12-04", busca="prova")), 1)
        d4 = [d for s in self.cal.mes(2026, 12, busca="prova")["semanas"] for d in s if d["data"] == "2026-12-04"][0]
        self.assertEqual(d4["total"], 1)

    def test_filtros_combinados_com_busca(self):
        self.assertEqual(len(self.cal.dia("2026-12-04", tipos={"tarefa"}, busca="cálculo")), 1)
        self.assertEqual(len(self.cal.dia("2026-12-04", disciplina_id=self.d, busca="prova")), 0)


if __name__ == "__main__":
    unittest.main()
