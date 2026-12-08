import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from organizador.ui.tema import estatisticas_visual as V, semana_visual, tarefas_visual  # noqa: F401
from organizador.ui.tema.paleta import P


class TestEstatisticasVisual(unittest.TestCase):
    def test_cores_vem_da_paleta(self):
        for cor in V.COR_TENDENCIA.values():
            self.assertIn(cor, P.values())
        self.assertEqual(set(V.COR_TENDENCIA), set(V.TOM_TENDENCIA))

    def test_cabe_na_janela_minima(self):
        conteudo = 900 - 210 - sum(V.MARGENS_PAGINA[::2])  # janela mínima - menu lateral - margens
        self.assertGreaterEqual(V.colunas(conteudo, V.CARTAO_MIN, 3), 2)
        self.assertEqual(V.colunas(100, V.CARTAO_MIN, 3), 1)
        self.assertEqual(V.colunas(5000, V.CARTAO_MIN, 3), 3)
        self.assertGreater(V.HISTORICO_LADO_A_LADO, conteudo)  # na janela mínima, detalhes ficam abaixo da lista

    def test_mesmas_medidas_das_outras_abas(self):
        self.assertEqual(V.MARGENS_PAGINA, (24, 18, 24, 16))  # aba Tarefas
        self.assertEqual((V.ALTURA_CONTROLE, V.ALTURA_ACAO), (36, 40))

    def test_textos_preenchidos(self):
        for d in (V.SUB, V.VAZIO, V.NOTA_CORRIGIR):
            self.assertTrue(all(isinstance(t, str) and t.strip() for t in d.values()))


if __name__ == "__main__":
    unittest.main()
