import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from organizador.servicos.cadastro_servico import ICONES_CATEGORIA as IC_SERV, ICONES_DISCIPLINA as ID_SERV
from organizador.ui.tema import disciplinas_visual as V

D = [{"id": 1, "nome": "Cálculo I", "codigo": "CAL101", "professor": "Ana Souza", "periodo_letivo": "2026.2", "arquivada": 0},
     {"id": 2, "nome": "Estrutura de Dados", "codigo": None, "professor": None, "periodo_letivo": "2026.1", "arquivada": 0},
     {"id": 3, "nome": "Antiga", "codigo": "OLD1", "professor": "Zé", "periodo_letivo": None, "arquivada": 1}]


class T(unittest.TestCase):
    def test_busca_campos_reais_sem_acento(self):
        self.assertEqual([d["id"] for d in V.filtrar(D, "calculo", "todas")], [1])
        self.assertEqual([d["id"] for d in V.filtrar(D, "cal101", "todas")], [1])
        self.assertEqual([d["id"] for d in V.filtrar(D, "souza", "todas")], [1])
        self.assertEqual([d["id"] for d in V.filtrar(D, "2026.1", "todas")], [2])
        self.assertEqual(V.filtrar(D, "inexistente", "todas"), [])
        self.assertEqual(len(V.filtrar(D, "  ", "todas")), 3)

    def test_estado(self):
        self.assertEqual([d["id"] for d in V.filtrar(D, "", "ativas")], [1, 2])
        self.assertEqual([d["id"] for d in V.filtrar(D, "", "arquivadas")], [3])
        self.assertEqual(len(V.filtrar(D, "", "todas")), 3)

    def test_rotulo_e_textos(self):
        self.assertEqual(V.rotulo_secundario(D[0]), "2026.2 · CAL101")
        self.assertEqual(V.rotulo_secundario(D[1]), "2026.1")
        self.assertEqual(V.rotulo_secundario({"codigo": "X"}), "X")
        self.assertEqual(V.rotulo_secundario({}), "")
        self.assertEqual((V.texto_tarefas(1), V.texto_tarefas(0), V.texto_tarefas(6)), ("1 tarefa", "0 tarefas", "6 tarefas"))
        self.assertEqual(V.texto_percentual({"percentual": None}), "—")
        self.assertEqual(V.texto_percentual({"percentual": 40}), "40%")
        self.assertEqual(V.valor_barra({"percentual": None}), 0)
        self.assertEqual(V.titulo_lista(4), "Disciplinas (4)")

    def test_selecao(self):
        self.assertEqual(V.selecao_apos(D[:2], 2), 2)
        self.assertEqual(V.selecao_apos(D[:2], 3), 1)
        self.assertIsNone(V.selecao_apos([], 1))
        self.assertEqual(V.selecao_apos(D[:2], None), 1)

    def test_camadas_nos_tamanhos_pedidos(self):
        side = 230  # barra lateral
        for janela, esperado in ((1920, "ampla"), (1640, "ampla"), (1366, "media"), (1280, "media"), (1024, "compacta")):
            self.assertEqual(V.camada(janela - side), esperado, janela)
        self.assertEqual(V.proporcao(1500), (35, 65))
        self.assertIsNone(V.proporcao(800))
        self.assertTrue(V.painel_lista_lado_a_lado(1000))
        self.assertFalse(V.painel_lista_lado_a_lado(899))

    def test_colunas_nunca_mais_que_cabe(self):
        # largura do detalhe por janela (≈65% da página): 3 colunas de info/categorias só quando há espaço
        self.assertEqual(V.colunas_categorias(int((1920 - 230) * .65)), 3)
        self.assertEqual(V.colunas_categorias(int((1366 - 230) * .64)), 2)
        self.assertEqual(V.colunas_info(int((1366 - 230) * .64)), 3)
        self.assertEqual(V.colunas_categorias(360), 1)
        for w in range(200, 2000, 10):
            self.assertIn(V.colunas_info(w), (1, 2, 3))
            self.assertLessEqual(V.colunas_info(w) * 150, max(w, 150))  # cartão de info ≥150 px
            self.assertLessEqual(V.colunas_categorias(w) * 200, max(w, 200))  # cartão de categoria ≥200 px

    def test_larguras_nos_tamanhos_pedidos(self):
        for janela in (1920, 1640, 1366, 1280, 1024):
            w = janela - 210
            lista, det = V.larguras(w)
            self.assertGreaterEqual(lista, V.LISTA_MIN)
            self.assertLessEqual(lista + 0, w)
            self.assertGreaterEqual(det, 520, janela)  # nenhum painel fica espremido demais
        l, d = V.larguras(1710)
        self.assertAlmostEqual(l / (1710 - 48), 0.35, places=2)  # ~35% na tela larga
        self.assertEqual(V.larguras(800)[0], 800 - 28)  # empilhado: largura toda

    def test_grade_e_altura(self):
        self.assertEqual(V.grade(4, 3), [(0, 0), (0, 1), (0, 2), (1, 0)])
        self.assertEqual(V.grade(0, 3), [])
        self.assertEqual(V.altura_lista_compacta(500), 200)
        self.assertEqual(V.altura_lista_compacta(1000), 260)
        self.assertEqual(V.altura_lista_compacta(100), 150)

    def test_icones_e_paleta(self):
        self.assertEqual(set(V.ICONES_DISCIPLINA), set(ID_SERV))
        self.assertEqual(set(V.ICONES_CATEGORIA), set(IC_SERV))
        self.assertEqual(V.icone(None), "book-open-text")
        self.assertEqual(V.icone("desconhecido"), "book-open-text")  # chave inexistente cai no ícone padrão
        self.assertEqual(V.icone(None, "etiqueta"), "tag")
        self.assertTrue(all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in V.PALETA))
        self.assertEqual(len(set(V.PALETA)), len(V.PALETA))


if __name__ == "__main__":
    unittest.main()
