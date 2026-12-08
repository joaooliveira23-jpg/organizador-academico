import unittest

from organizador.ui.tema import tarefas_visual as T

H = "2026-12-02"


def t(i=1, **k):
    return {"id": i, "titulo": f"T{i}", "descricao": None, "prazo": "2026-12-05", "hora": None, "status": "a_fazer", "prioridade": "media",
            "disciplina_id": None, "criado_em": f"2026-11-{i:02d} 10:00:00", "concluida_em": None, **k}


class TestIndicadores(unittest.TestCase):
    def test_contagem_e_sobreposicao(self):
        ts = [t(1, prazo="2026-11-30"), t(2, status="em_andamento", prazo="2026-12-01"), t(3, status="concluida", prazo="2026-11-20"),
              t(4, status="cancelada"), t(5, prazo=None), t(6, prazo=H)]
        r = T.indicadores(ts, H)
        self.assertEqual(r, {"total": 6, "concluidas": 1, "pendentes": 4, "atrasadas": 2})  # atrasadas ⊂ pendentes

    def test_concluida_nunca_e_atrasada(self):
        self.assertFalse(T.atrasada(t(status="concluida", prazo="2020-01-01"), H))
        self.assertFalse(T.atrasada(t(prazo=H), H))  # hoje não é atrasada
        self.assertFalse(T.atrasada(t(prazo=None), H))
        self.assertTrue(T.atrasada(t(prazo="2026-12-01"), H))

    def test_rapidos_e_contagens(self):
        ts = [t(1, prazo="2026-11-30"), t(2, status="concluida"), t(3), t(4, status="cancelada")]
        self.assertEqual(T.contagens_rapidas(ts, H), {"todas": 4, "pendentes": 2, "concluidas": 1, "atrasadas": 1})

    def test_atalhos_do_inicio(self):
        self.assertEqual(T.rapido_de_status("abertas"), ("pendentes", None))
        self.assertEqual(T.rapido_de_status("atrasadas"), ("atrasadas", None))
        self.assertEqual(T.rapido_de_status("concluida"), ("concluidas", None))
        self.assertEqual(T.rapido_de_status(None), ("todas", None))
        self.assertEqual(T.rapido_de_status("em_andamento"), ("todas", "em_andamento"))


class TestPrazo(unittest.TestCase):
    def test_relativos(self):
        self.assertEqual(T.prazo_info(t(prazo="2026-12-03"), H), ("03/12/2026", "Amanhã", "normal"))
        self.assertEqual(T.prazo_info(t(prazo="2026-12-08"), H), ("08/12/2026", "Em 6 dias", "normal"))
        self.assertEqual(T.prazo_info(t(prazo="2026-11-30"), H), ("30/11/2026", "Atrasada há 2 dias", "atrasado"))
        self.assertEqual(T.prazo_info(t(prazo="2026-12-01"), H)[1], "Atrasada há 1 dia")
        self.assertEqual(T.prazo_info(t(prazo=H), H), ("02/12/2026", "Hoje", "hoje"))
        self.assertEqual(T.prazo_info(t(prazo=None), H), ("Sem prazo", "", "sem"))

    def test_concluida_preserva_data_sem_alerta(self):
        d, rel, est = T.prazo_info(t(status="concluida", prazo="2026-11-20", concluida_em="2026-11-25 09:00:00"), H)
        self.assertEqual((d, est), ("20/11/2026", "concluida"))
        self.assertEqual(rel, "Concluída em 25/11")

    def test_hora(self):
        self.assertEqual(T.prazo_info(t(prazo="2026-12-03", hora="14:00"), H)[0], "03/12/2026 14:00")


class TestBuscaOrdem(unittest.TestCase):
    def test_busca_titulo_descricao_disciplina_sem_acento(self):
        x = t(1, titulo="Lista de Cálculo", descricao="derivadas parciais")
        self.assertTrue(T.casa_busca(x, "calculo"))
        self.assertTrue(T.casa_busca(x, "PARCIAIS"))
        self.assertTrue(T.casa_busca(x, "estrutura", "Estrutura de Dados"))
        self.assertFalse(T.casa_busca(x, "física"))
        self.assertTrue(T.casa_busca(x, "   "))

    def test_ordenacoes(self):
        ts = [t(1, titulo="b", prioridade="baixa", disciplina_id=2, status="concluida"), t(2, titulo="A", prioridade="alta", disciplina_id=1),
              t(3, titulo="c", prioridade="media", disciplina_id=None, status="em_andamento")]
        nomes = {1: "Zeta", 2: "Alfa"}
        ids = lambda o: [x["id"] for x in T.ordenar(ts, o, nomes)]
        self.assertEqual(ids("prazo"), [2, 3, 1])  # ordem do repositório, com as concluídas no fim
        self.assertEqual(ids("prioridade"), [2, 3, 1])
        self.assertEqual(ids("nome"), [2, 1, 3])
        self.assertEqual(ids("disciplina"), [1, 2, 3])  # Alfa, Zeta, sem disciplina por último
        self.assertEqual(ids("status"), [3, 2, 1])  # em andamento, a fazer, concluída
        self.assertEqual(ids("criacao"), [3, 2, 1])  # mais recentes primeiro
        with self.assertRaises(ValueError):
            T.ordenar(ts, "xyz", nomes)


class TestSelecao(unittest.TestCase):
    def test_intervalo_e_textos(self):
        self.assertEqual(T.selecao_intervalo([5, 6, 7, 8], 8, 6), [6, 7, 8])
        self.assertEqual(T.selecao_intervalo([5, 6], 99, 6), [6])
        self.assertEqual([T.texto_selecao(n) for n in (0, 1, 3)], ["Nenhuma tarefa selecionada", "1 tarefa selecionada", "3 tarefas selecionadas"])

    def test_acoes(self):
        self.assertEqual(T.acoes_habilitadas([], False), {k: False for k in ("editar", "alternar", "adiar", "duplicar", "lixeira")})
        self.assertTrue(T.acoes_habilitadas([t()], False)["editar"])
        self.assertFalse(T.acoes_habilitadas([t(1), t(2)], False)["editar"])  # editar só com uma
        self.assertTrue(T.acoes_habilitadas([t(1), t(2)], False)["lixeira"])
        self.assertEqual(T.acoes_habilitadas([t()], True), {"restaurar": True, "excluir": True})
        self.assertEqual(T.rotulo_alternar([t(status="concluida"), t(2, status="concluida")]), "Reabrir")
        self.assertEqual(T.rotulo_alternar([t(status="concluida"), t(2)]), "Concluir")


class TestCamadas(unittest.TestCase):
    def test_tamanhos(self):
        larg = {j: j - 210 for j in (1920, 1640, 1366, 1280, 1024)}
        self.assertEqual([T.camada(larg[j]) for j in (1920, 1640, 1366, 1280, 1024)], ["amplo", "amplo", "amplo", "medio", "medio"])
        self.assertFalse(T.cartao_duas_linhas(larg[1024]))  # 814 px ainda cabe em uma linha
        self.assertTrue(T.cartao_duas_linhas(690))  # janela mínima do app (900 px)
        self.assertTrue(T.filtros_em_duas_linhas(814))
        self.assertFalse(T.filtros_em_duas_linhas(1070))
        self.assertTrue(T.cabecalho_em_duas_linhas(814))
        self.assertEqual(sum(T.PROPORCOES), 100)

    def test_uma_linha_cabe(self):
        # soma das larguras mínimas das colunas (ver tarefas.py) + espaçamentos + margens do cartão deve caber na menor largura de 1 linha
        minimos, spacing, margens = 40 + 150 + 118 + 100 + 140 + 32, 5 * 10, 12 + 6 + 5
        self.assertLessEqual(minimos + spacing + margens + 2 * T.margens(800)[0], 800)


if __name__ == "__main__":
    unittest.main()


class TestEtiquetaStatus(unittest.TestCase):
    """Hierarquia dos cartões: o status só aparece quando acrescenta informação."""

    def test_a_fazer_no_prazo_sem_etiqueta(self):
        self.assertIsNone(T.etiqueta_status(t(), H))
        self.assertIsNone(T.etiqueta_status(t(prazo=None), H))

    def test_atrasada_vence_o_status(self):
        for st in ("a_fazer", "em_andamento"):
            nome, cor, _ = T.etiqueta_status(t(status=st, prazo="2026-11-30"), H)
            self.assertEqual((nome, cor), ("Atrasada", T.P["perigo"]))

    def test_demais_status_aparecem(self):
        self.assertEqual(T.etiqueta_status(t(status="em_andamento"), H)[0], T.NOME_STATUS["em_andamento"])
        self.assertEqual(T.etiqueta_status(t(status="concluida", prazo="2026-11-01"), H)[0], T.NOME_STATUS["concluida"])
