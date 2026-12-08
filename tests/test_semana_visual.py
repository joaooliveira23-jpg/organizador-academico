import unittest

from organizador.ui.tema import semana_visual as V

MENU = 210  # largura do menu lateral


def area(janela_w, janela_h):
    return janela_w - MENU, janela_h - 40


class TestResponsividadeSemana(unittest.TestCase):
    def test_sete_dias_cabem_em_todos_os_tamanhos_pedidos(self):
        for w, h in ((1920, 1080), (1640, 928), (1366, 768), (1280, 800), (1024, 768)):
            self.assertTrue(V.cabem_sete_dias(area(w, h)[0]), (w, h))

    def test_camadas_e_itens(self):
        self.assertEqual([V.camada(area(w, 900)[0]) for w in (1920, 1640, 1366, 1280, 1024)],
                         ["amplo", "amplo", "medio", "medio", "pequeno"])
        self.assertEqual(V.itens_visiveis(area(1640, 928)[1]), 3)
        self.assertEqual(V.itens_visiveis(area(1280, 800)[1]), 2)
        self.assertEqual(V.itens_visiveis(area(1366, 768)[1]), 2)

    def test_reorganizacao(self):
        self.assertTrue(V.paineis_lado_a_lado(1070))
        self.assertFalse(V.paineis_lado_a_lado(814))  # empilha
        self.assertTrue(V.filtros_em_segunda_linha(814))
        self.assertFalse(V.filtros_em_segunda_linha(1070))
        self.assertTrue(V.abreviar_dias(814))
        self.assertFalse(V.abreviar_dias(1430))

    def test_margens_diminuem_em_janelas_menores(self):
        self.assertGreater(V.margens(1500)[0], V.margens(1100)[0])
        self.assertGreater(V.margens(1100)[0], V.margens(900)[0])


if __name__ == "__main__":
    unittest.main()
