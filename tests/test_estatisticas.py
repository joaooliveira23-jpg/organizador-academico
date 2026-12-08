import sys
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from test_foco import Relogio
from test_nucleo import Base
from organizador.servicos import estatisticas_servico as E
from organizador.servicos.foco_servico import SEM_DISCIPLINA

D = date
HOJE = datetime(2026, 12, 3, 20)  # quinta-feira; semana atual = 30/11 a 06/12/2026


class Periodos(unittest.TestCase):
    def test_semana_segunda_a_domingo_e_mes(self):
        self.assertEqual(E.semana(D(2026, 12, 6)), E.Periodo("semana", D(2026, 11, 30), D(2026, 12, 6)))
        self.assertEqual(E.mes(D(2026, 2, 10)), E.Periodo("mes", D(2026, 2, 1), D(2026, 2, 28)))
        self.assertEqual(E.mes(D(2028, 2, 10)).fim, D(2028, 2, 29))

    def test_sugestao_de_comparacao(self):
        self.assertEqual(E.sugerir_comparacao(E.semana(D(2026, 1, 1))), E.semana(D(2025, 12, 25)))  # virada de ano
        self.assertEqual(E.sugerir_comparacao(E.mes(D(2026, 1, 15))), E.mes(D(2025, 12, 1)))
        self.assertEqual(E.sugerir_comparacao(E.mes(D(2026, 3, 31))), E.mes(D(2026, 2, 1)))
        i = E.intervalo(D(2026, 11, 10), D(2026, 11, 19))  # 10 dias -> os 10 dias anteriores
        self.assertEqual(E.sugerir_comparacao(i), E.intervalo(D(2026, 10, 31), D(2026, 11, 9)))

    def test_rotulos(self):
        h = D(2026, 12, 3)
        self.assertEqual(E.rotulo(E.semana(h), h), "Semana atual")
        self.assertEqual(E.rotulo(E.semana(D(2026, 11, 26)), h), "Semana anterior")
        self.assertEqual(E.rotulo(E.semana(D(2026, 11, 18)), h), "16–22 nov")
        self.assertEqual(E.rotulo(E.semana(D(2026, 11, 3)), h), "2–8 nov")
        self.assertEqual(E.rotulo(E.semana(D(2026, 10, 28)), h), "26 out – 1 nov")
        self.assertEqual(E.rotulo(E.semana(D(2025, 12, 31)), h), "29 dez 2025 – 4 jan 2026")
        self.assertEqual(E.rotulo(E.mes(h), h), "Mês atual")
        self.assertEqual(E.rotulo(E.mes(D(2026, 11, 2)), h), "Mês anterior")
        self.assertEqual(E.rotulo(E.mes(D(2025, 11, 2)), h), "Novembro 2025")
        self.assertEqual(E.datas_completas(E.semana(h)), "30/11/2026 – 06/12/2026")
        self.assertEqual(E.datas_seletor(E.semana(h)), "30 nov–6 dez 2026")
        self.assertEqual(E.datas_seletor(E.semana(D(2026, 11, 25))), "23–29 nov 2026")
        self.assertEqual(E.datas_seletor(E.semana(D(2026, 1, 1))), "29 dez 2025–4 jan 2026")
        self.assertEqual(E.datas_seletor(E.mes(h)), "Dezembro 2026")
        self.assertEqual(E.rotulo_seletor(E.semana(h), h), "Semana atual")
        self.assertEqual(E.rotulo_seletor(E.semana(D(2026, 11, 25)), h), "23–29 nov 2026")
        self.assertEqual(E.rotulo_seletor(E.mes(h), h), "Mês atual")

    def test_comparacao_semana_em_andamento_corta_nos_dias_decorridos(self):
        h = D(2026, 12, 4)  # sexta
        c = E.comparar(E.semana(h), E.semana(D(2026, 11, 27)), h)
        self.assertEqual(c["corte"], 5)
        self.assertEqual(c["atual"], (D(2026, 11, 30), h, 5))
        self.assertEqual(c["ref"], (D(2026, 11, 23), D(2026, 11, 27), 5))  # segunda a sexta nas duas

    def test_comparacao_periodos_completos_de_duracoes_diferentes(self):
        h = D(2026, 12, 3)
        c = E.comparar(E.mes(D(2026, 11, 1)), E.mes(D(2026, 10, 1)), h)
        self.assertEqual((c["corte"], c["mesma_duracao"], c["atual"][2], c["ref"][2]), (None, False, 30, 31))

    def test_rotulo_dentro_da_frase(self):
        self.assertEqual(E.com_preposicao("Setembro"), "em setembro")
        self.assertEqual(E.com_preposicao("Semana anterior"), "na semana anterior")
        self.assertEqual(E.com_preposicao("16–22 nov"), "em 16–22 nov")

    def test_formato_de_duracao(self):
        self.assertEqual([E.fmt_duracao(x) for x in (0, 30, 60, 3600, 3900, 7500)],
                         ["0min", "< 1min", "1min", "1h", "1h 5min", "2h 5min"])


class Estatisticas(Base):
    def setUp(self):
        super().setUp()
        self.rel = Relogio(HOJE)
        self.f = self.ctx.foco
        self.f.agora = self.rel
        self.e = self.ctx.estatisticas
        self.calc = self.ctx.disciplinas.criar(nome="Cálculo I", cor="#22BDF2")
        self.fis = self.ctx.disciplinas.criar(nome="Física", cor="#F59E0B")
        self.cat = self.ctx.categorias.criar(nome="Lista")
        self.t1 = self.s.criar("Lista 4", disciplina_id=self.calc, categoria_id=self.cat, prazo="2026-12-02")
        self.t2 = self.s.criar("Resumo", disciplina_id=self.calc, prazo="2026-11-25")

    def ins(self, data, tempo_s, tarefa_id=None, disciplina_id=None, estado="completed", tipo="foco", modo="pomodoro",
            origem="cronometro", natural=1, titulo=None):
        """Sessão gravada direto no banco (datas arbitrárias), no formato que o FocoServico grava."""
        t = self.ctx.tarefas.r.obter(tarefa_id) if tarefa_id else None
        did = t["disciplina_id"] if t else disciplina_id
        nome = self.ctx.disciplinas.obter(did)["nome"] if did else None
        self.ctx.conn.execute(
            "INSERT INTO sessao_foco(tarefa_id, tarefa_titulo, disciplina_id, disciplina_nome, tipo, estado, data, inicio, fim, "
            "duracao_planejada_s, tempo_focado_s, concluida_naturalmente, modo, origem, alvo) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (tarefa_id, titulo or (t["titulo"] if t else "Estudo"), did, nome, tipo, estado, data, f"{data} 10:00:00",
             f"{data} 11:00:00", tempo_s, tempo_s, natural, modo, origem, "tarefa" if tarefa_id else "disciplina"))
        self.ctx.conn.commit()

    def sem(self, d=None):
        return E.semana(d or HOJE.date())

    # --- regras de contagem ---
    def test_conta_so_tempo_estudado_e_separa_medidas(self):
        self.ins("2026-12-01", 1500, self.t1)                                          # pomodoro concluído
        self.ins("2026-12-01", 900, self.t1, natural=0)                                # encerrado antes do fim (parcial)
        self.ins("2026-12-02", 1200, self.t2, modo="livre", natural=1)                 # cronômetro livre
        self.ins("2026-12-02", 300, self.t1, tipo="pausa_curta")                       # pausa: fora
        self.ins("2026-12-02", 700, self.t1, estado="cancelled", natural=0)            # cancelada/descartada: fora
        self.ins("2026-12-03", 400, self.t1, estado="running", natural=0)              # em andamento: fora
        self.f.registrar_manual(disciplina_id=self.calc, data="2026-12-03", duracao_s=1800)  # manual
        v = self.e.visao_geral(self.sem())
        self.assertEqual((v["total_s"], v["registros"], v["dias_estudados"], v["pomodoros"]), (1500 + 900 + 1200 + 1800, 4, 3, 1))
        self.assertEqual(v["tarefas_concluidas"], 0)  # medida diferente: nenhuma tarefa concluída

    def test_totais_graficos_e_historico_batem_e_paginacao_nao_afeta(self):
        for i in range(12):
            self.ins(f"2026-11-{17 + i % 7:02d}", 600 + i * 60, self.t1 if i % 3 else self.t2)
        self.ins("2026-11-20", 900, disciplina_id=self.fis)
        self.ins("2026-11-21", 450)  # sem disciplina
        p = E.semana(D(2026, 11, 18))
        v = self.e.visao_geral(p)
        h = self.e.historico(p, limite=5)
        self.assertEqual(len(h["itens"]), 5)
        self.assertTrue(h["tem_mais"])
        self.assertEqual(v["total_s"], sum(x["tempo_s"] for x in v["serie"]))
        self.assertEqual(v["total_s"], sum(g["tempo_s"] for g in v["por_disciplina"]))
        self.assertEqual((h["total_s"], h["registros"], h["dias_estudados"]), (v["total_s"], v["registros"], v["dias_estudados"]))
        tudo = self.e.historico(p, limite=None)["itens"]
        self.assertEqual(sum(x["tempo_s"] for x in tudo), v["total_s"])
        for g in v["por_disciplina"]:  # filtro por disciplina no histórico = barra do gráfico
            self.assertEqual(self.e.historico(p, disciplina_id=g["disciplina_id"])["total_s"], g["tempo_s"])
        self.assertIn("Sem disciplina", [g["nome"] for g in v["por_disciplina"]])
        d = self.e.detalhe(self.calc, p)
        self.assertEqual(d["atual"]["total_s"], next(g["tempo_s"] for g in v["por_disciplina"] if g["disciplina_id"] == self.calc))
        self.assertEqual(d["atual"]["total_s"], sum(a["tempo_s"] for a in d["atividades"]))

    def test_visao_geral_filtrada_por_disciplina_e_comparada(self):
        self.ins("2026-11-24", 1800, self.t1)   # semana anterior, dentro do corte (até quinta)
        self.ins("2026-11-29", 3600, self.t1)   # domingo anterior: fora do corte
        self.ins("2026-12-01", 4200, self.t1)
        self.ins("2026-12-02", 900, disciplina_id=self.fis)
        v = self.e.visao_geral(self.sem(), disciplina_id=self.calc)
        self.assertEqual((v["total_s"], [g["nome"] for g in v["por_disciplina"]]), (4200, ["Cálculo I"]))
        self.assertEqual(sum(x["tempo_s"] for x in v["serie"]), v["total_s"])
        c = v["comparacao"]
        self.assertEqual((c["ref_total_s"], c["diferenca_s"], c["corte"]), (1800, 2400, 4))
        self.assertEqual(E.texto_comparacao(c), "40min a mais que na semana anterior (mesmos dias)")
        v = self.e.visao_geral(E.semana(D(2026, 11, 25)))
        self.assertEqual(E.texto_comparacao(v["comparacao"]), "Nenhum registro na semana anterior")

    def test_produtividade_compara_todas_as_disciplinas_com_a_semana_anterior(self):
        self.ins("2026-11-24", 1800, self.t1)                         # anterior, dentro do corte (até quinta)
        self.ins("2026-11-25", 1200, disciplina_id=self.fis)
        self.ins("2026-11-30", 3600, self.t1)                         # atual
        self.ins("2026-12-02", 600, disciplina_id=self.fis)
        v = self.e.visao_geral(self.sem(), disciplina_id=self.fis)    # o filtro NÃO muda a produtividade
        pr = v["produtividade"]
        self.assertEqual((pr["atual_total_s"], pr["ref_total_s"], pr["diferenca_s"], pr["tendencia"]), (4200, 3000, 1200, "aumento"))
        self.assertEqual(round(pr["diferenca_pct"]), 40)
        self.assertEqual((v["total_s"], v["comparacao"]["diferenca_s"]), (600, -600))  # o filtro vale para o resto
        self.ins("2026-12-01", 1200, disciplina_id=self.fis)
        self.assertEqual(self.e.visao_geral(self.sem())["produtividade"]["tendencia"], "aumento")
        vazio = self.e.visao_geral(E.semana(D(2026, 10, 7)))["produtividade"]
        self.assertEqual((vazio["diferenca_s"], vazio["diferenca_pct"], vazio["tendencia"]), (0, None, "estavel"))

    def test_historico_agrupado_por_dia_e_textos_do_detalhe(self):
        self.ins("2026-12-02", 1500, self.t1)
        self.ins("2026-12-03", 1200, self.t2, modo="livre")
        self.f.registrar_manual(disciplina_id=self.fis, data="2026-12-03", inicio="17:20", fim="18:10")
        self.f.registrar_manual(disciplina_id=self.fis, data="2026-12-01", duracao_s=600)
        itens = self.e.historico(self.sem())["itens"]
        g = E.agrupar_por_dia(itens, HOJE.date())
        self.assertEqual([(x["titulo"], len(x["itens"])) for x in g],
                         [("Qui, 3 de dezembro", 2), ("Qua, 2 de dezembro", 1), ("Ter, 1 de dezembro", 1)])
        manual = g[0]["itens"][0]
        self.assertEqual((E.hora_registro(manual), E.atividade(manual), E.situacao_sessao(manual)),
                         ("17:20", "Estudo direto", "Lançamento manual"))
        self.assertEqual(E.hora_registro(g[2]["itens"][0]), "—")  # manual só com a duração
        self.assertEqual((E.atividade(g[1]["itens"][0]), E.situacao_sessao(g[1]["itens"][0])), ("Lista 4", "Pomodoro completo"))
        self.assertEqual(E.data_longa("2026-12-03"), "3 de dezembro de 2026")
        self.assertEqual(E.cabecalho_dia("2025-12-30", HOJE.date()), "Ter, 30 de dezembro de 2025")

    def test_composicao_por_dia_para_o_hover(self):
        self.ins("2026-12-01", 2700, self.t1)                         # um dia, uma matéria
        self.ins("2026-12-02", 2700, self.t1)                         # vários: Cálculo 45min, Física 30min, sem 15min
        self.ins("2026-12-02", 1800, disciplina_id=self.fis)
        self.ins("2026-12-02", 900)
        self.ins("2026-12-02", 600, self.t1, tipo="pausa_curta")      # pausa: fora também da composição
        v = self.e.visao_geral(self.sem())
        dia = {x["ini"].isoformat(): x for x in v["serie"]}
        um = dia["2026-12-01"]["composicao"]
        self.assertEqual([(c["nome"], c["cor"], c["pct"]) for c in um], [("Cálculo I", "#22BDF2", 100)])
        varios = dia["2026-12-02"]
        self.assertEqual([(c["nome"], c["tempo_s"]) for c in varios["composicao"]],
                         [("Cálculo I", 2700), ("Física", 1800), ("Sem disciplina", 900)])
        self.assertEqual(sum(c["tempo_s"] for c in varios["composicao"]), varios["tempo_s"])  # segmentos = coluna
        self.assertAlmostEqual(sum(c["pct"] for c in varios["composicao"]), 100)
        self.assertAlmostEqual(varios["composicao"][1]["pct"], 100 * 1800 / 5400)               # em segundos, sem arredondar
        self.assertIsNone(varios["composicao"][2]["cor"])                                         # sem disciplina: neutra
        self.assertEqual((dia["2026-11-30"]["composicao"], dia["2026-12-06"]["composicao"]), ([], []))  # zero / futuro
        self.assertEqual(sum(x["tempo_s"] for x in v["serie"]), v["total_s"])
        # cor cadastrada muda -> os dois gráficos mudam (busca por ID)
        self.ctx.disciplinas.atualizar(self.calc, cor="#FF00AA")
        v2 = self.e.visao_geral(self.sem())
        self.assertEqual(v2["serie"][2]["composicao"][0]["cor"], "#FF00AA")
        self.assertEqual(next(g["cor"] for g in v2["por_disciplina"] if g["disciplina_id"] == self.calc), "#FF00AA")
        # intervalo longo agrupado por semana também traz a composição somada
        v3 = self.e.visao_geral(E.intervalo(D(2026, 9, 1), D(2026, 12, 3)))
        ultima = v3["serie"][-1]
        self.assertEqual(sum(c["tempo_s"] for c in ultima["composicao"]), ultima["tempo_s"])

    def test_ultimos_registros(self):
        for i, dia in enumerate(("2026-11-30", "2026-12-01", "2026-12-02", "2026-12-02", "2026-12-03", "2026-12-03", "2026-12-03")):
            self.ins(dia, 600 + i, self.t1)
        self.ins("2026-12-03", 999, self.t1, tipo="pausa_curta")         # pausa nunca aparece
        r = self.e.visao_geral(self.sem())["recentes"]
        self.assertEqual(len(r), E.N_RECENTES)
        self.assertEqual([x["data"] for x in r], sorted((x["data"] for x in r), reverse=True))
        self.assertNotIn(999, [x["tempo_s"] for x in r])
        self.assertEqual({"disciplina", "origem_nome", "tempo_s", "titulo"} <= set(r[0]), True)

    def test_filtro_de_origem(self):
        self.ins("2026-12-01", 600, self.t1)
        self.ins("2026-12-01", 900, self.t1, modo="livre")
        self.f.registrar_manual(tarefa_id=self.t1, data="2026-12-02", duracao_s=1200)
        tot = {o: self.e.visao_geral(self.sem(), origem=o)["total_s"] for o in E.ORIGENS}
        self.assertEqual(tot, {"pomodoro": 600, "livre": 900, "manual": 1200})
        self.assertEqual(self.e.origens_presentes(), ["pomodoro", "livre", "manual"])

    # --- vínculo com a disciplina ---
    def test_troca_de_disciplina_leva_o_tempo_e_tarefa_excluida_preserva_historico(self):
        self.ins("2026-12-01", 1200, self.t2)
        self.s.editar(self.t2, disciplina_id=self.fis)
        v = self.e.visao_geral(self.sem())
        self.assertEqual([(g["nome"], g["tempo_s"]) for g in v["por_disciplina"]], [("Física", 1200)])
        self.ins("2026-12-02", 600, self.t1)
        self.s.lixeira(self.t1)
        self.s.excluir_definitivo(self.t1)
        d = self.e.detalhe(self.calc, self.sem())
        self.assertEqual(d["atual"]["total_s"], 600)  # disciplina gravada na sessão
        ex = next(a for a in d["atividades"] if a["tipo"] == "excluidas")
        self.assertEqual((ex["itens"][0]["titulo"], ex["itens"][0]["excluida"]), ("Lista 4", True))

    def test_disciplina_arquivada_continua_nas_estatisticas(self):
        self.ins("2026-12-01", 900, self.t1)
        self.ctx.cadastros.arquivar(self.calc)
        g = self.e.visao_geral(self.sem())["por_disciplina"][0]
        self.assertEqual((g["nome"], g["tempo_s"], g["arquivada"]), ("Cálculo I", 900, True))
        self.assertEqual(self.e.detalhe(self.calc, self.sem())["disciplina"]["arquivada"], True)

    def test_tempo_por_atividade(self):
        self.ins("2026-12-01", 1200, self.t1)                                 # categoria Lista
        self.ins("2026-12-02", 600, self.t2)                                  # sem categoria
        self.f.registrar_manual(disciplina_id=self.calc, data="2026-12-02", duracao_s=600)  # estudo direto
        a = {x["nome"]: (x["tempo_s"], round(x["pct"])) for x in self.e.detalhe(self.calc, self.sem())["atividades"]}
        self.assertEqual(a, {"Lista": (1200, 50), "Sem categoria": (600, 25), "Estudo direto": (600, 25)})

    # --- comparação ---
    def test_semana_em_andamento_compara_mesmos_dias_e_serie_sem_pontos_futuros(self):
        self.ins("2026-11-24", 1800, self.t1)   # terça anterior: entra (até quinta)
        self.ins("2026-11-28", 3600, self.t1)   # sábado anterior: fora do corte
        self.ins("2026-12-01", 2400, self.t1)
        d = self.e.detalhe(self.calc, self.sem())
        self.assertEqual((d["corte"], d["atual"]["total_s"], d["ref"]["total_s"]), (4, 2400, 1800))
        self.assertEqual((d["diferenca_s"], round(d["diferenca_pct"]), d["tendencia"]), (600, 33, "aumento"))
        serie = d["atual"]["serie"]
        self.assertEqual([x["acumulado_s"] for x in serie], [0, 2400, 2400, 2400, None, None, None])  # dias sem estudo: nível
        self.assertTrue(all(x["futuro"] for x in serie[4:]))
        self.assertEqual(d["ref"]["serie"][4]["acumulado_s"], None)  # referência encerra no corte
        self.assertEqual((d["atual"]["rotulo"], d["ref"]["rotulo"]), ("Semana atual", "Semana anterior"))
        self.assertIn("10min a mais na semana atual do que na semana anterior", d["frases"][0])

    def test_semanas_antigas_completas(self):
        a, r = E.semana(D(2026, 11, 18)), E.semana(D(2026, 11, 4))
        self.ins("2026-11-22", 3600, self.t1)
        self.ins("2026-11-08", 1800, self.t1)
        d = self.e.detalhe(self.calc, a, r)
        self.assertEqual((d["corte"], d["atual"]["dias"], d["ref"]["dias"], d["diferenca_s"]), (None, 7, 7, 1800))
        self.assertEqual((d["atual"]["rotulo"], d["ref"]["rotulo"]), ("16–22 nov", "2–8 nov"))

    def test_referencia_zero_sem_porcentagem_e_periodo_sem_registros(self):
        self.ins("2026-12-01", 1500, self.t1)
        d = self.e.detalhe(self.calc, self.sem())
        self.assertEqual((d["ref"]["total_s"], d["diferenca_s"], d["diferenca_pct"]), (0, 1500, None))
        self.assertIn("não há registros", d["frases"][0])
        vazio = self.e.detalhe(self.fis, self.sem())
        self.assertEqual((vazio["atual"]["total_s"], vazio["tendencia"]), (0, "estavel"))
        self.assertEqual(vazio["frases"][0], "Nenhum estudo registrado nos dois períodos.")
        v = self.e.visao_geral(E.semana(D(2026, 10, 7)))
        self.assertEqual((v["total_s"], v["dias_estudados"], v["por_disciplina"], v["futuro"]), (0, 0, [], False))

    def test_periodo_futuro_difere_de_sem_registros(self):
        v = self.e.visao_geral(E.semana(D(2026, 12, 10)))
        self.assertTrue(v["futuro"])
        self.assertTrue(all(x["futuro"] for x in v["serie"]))
        v = self.e.visao_geral(self.sem())
        self.assertEqual([x["futuro"] for x in v["serie"]], [False] * 4 + [True] * 3)

    def test_virada_de_mes_e_de_ano(self):
        self.ins("2025-12-30", 600, self.t1)
        self.ins("2026-01-02", 1200, self.t1)
        p = E.semana(D(2026, 1, 1))  # 29/12/2025 a 04/01/2026
        v = self.e.visao_geral(p)
        self.assertEqual((v["total_s"], v["dias_estudados"]), (1800, 2))
        self.assertEqual(self.e.visao_geral(E.mes(D(2026, 1, 1)))["total_s"], 1200)
        d = self.e.detalhe(self.calc, E.mes(D(2026, 1, 1)))
        self.assertEqual((d["ref"]["periodo"].ini, d["ref"]["total_s"]), (D(2025, 12, 1), 600))
        self.assertEqual(d["ref"]["rotulo"], "Dezembro 2025")

    def test_intervalos_de_duracoes_diferentes_informam_dias_e_media(self):
        self.ins("2026-11-02", 3000, self.t1)
        self.ins("2026-11-12", 3000, self.t1)
        d = self.e.detalhe(self.calc, E.intervalo(D(2026, 11, 10), D(2026, 11, 14)), E.intervalo(D(2026, 11, 1), D(2026, 11, 9)))
        self.assertFalse(d["mesma_duracao"])
        self.assertTrue(any("cobrem 5 e 9 dias" in f for f in d["frases"]))
        self.assertEqual((d["atual"]["media_dia_s"], round(d["ref"]["media_dia_s"])), (600, 333))

    # --- tarefas planejadas ---
    def test_tarefas_planejadas_e_concluidas_ate_o_fim_do_trecho(self):
        t3 = self.s.criar("Prova", disciplina_id=self.calc, prazo="2026-12-01")
        t4 = self.s.criar("Cancelada", disciplina_id=self.calc, prazo="2026-12-01")
        self.s.editar(t4, status="cancelada")
        sub = self.s.criar("Subtarefa", disciplina_id=self.calc, prazo="2026-12-01", tarefa_pai_id=t3)
        self.ctx.conn.execute("UPDATE tarefa SET status='concluida', concluida_em='2026-12-02 10:00:00' WHERE id IN (?, ?)",
                              (self.t1, sub))
        self.ctx.conn.execute("UPDATE tarefa SET status='concluida', concluida_em='2026-12-05 10:00:00' WHERE id=?", (t3,))
        self.ctx.conn.commit()
        x = self.e.tarefas_planejadas(self.calc, D(2026, 11, 30), D(2026, 12, 3))
        self.assertEqual(x, {"planejadas": 2, "concluidas": 1, "taxa": 50})  # t3 concluída depois do trecho
        self.assertEqual(self.e.tarefas_planejadas(self.fis, D(2026, 11, 30), D(2026, 12, 3))["taxa"], None)
        d = self.e.detalhe(self.calc, self.sem())
        self.assertEqual((d["atual"]["tarefas"]["planejadas"], d["ref"]["tarefas"]["planejadas"]), (2, 1))
        self.assertFalse(any("tarefa" in f.lower() for f in d["frases"]))  # o detalhe não mostra mais tarefas

    # --- registro manual: cadastro e correção ---
    def test_corrigir_registro_manual(self):
        sid = self.f.registrar_manual(tarefa_id=self.t1, data="2026-12-01", duracao_s=1800)
        self.f.atualizar_manual(sid, disciplina_id=self.fis, data="2026-12-02", inicio="14:00", fim="15:30")
        x = self.e.historico(self.sem())["itens"][0]
        self.assertEqual((x["id"], x["disciplina"], x["tempo_s"], x["data"], x["origem"]), (sid, "Física", 5400, "2026-12-02", "manual"))
        with self.assertRaises(ValueError):
            self.f.atualizar_manual(sid, disciplina_id=self.fis, data="2026-12-09", duracao_s=60)  # futuro
        with self.assertRaises(ValueError):
            self.f.atualizar_manual(sid, disciplina_id=self.fis, duracao_s=0)
        self.assertEqual(self.e.visao_geral(self.sem())["total_s"], 5400)  # corrigido, sem duplicar

    def test_sessao_cronometrada_nao_pode_ser_editada(self):
        self.ins("2026-12-01", 1500, self.t1)
        sid = self.e.historico(self.sem())["itens"][0]["id"]
        self.assertFalse(self.e.historico(self.sem())["itens"][0]["editavel"])
        with self.assertRaises(ValueError):
            self.f.atualizar_manual(sid, tarefa_id=self.t1, duracao_s=60)

    def test_meta_semanal_independente_da_meta_do_foco(self):
        self.assertEqual(self.e.visao_geral(self.sem())["meta_semanal_s"], 0)
        self.e.definir_meta_semanal(10)
        self.assertEqual(self.e.visao_geral(self.sem())["meta_semanal_s"], 36000)
        self.assertEqual(self.e.visao_geral(E.mes(HOJE.date()))["meta_semanal_s"], 0)
        self.assertEqual(self.f.config()["meta_diaria"], 4)
        with self.assertRaises(ValueError):
            self.e.definir_meta_semanal(-1)

    def test_fluxo_real_do_foco_pausa_e_cancelamento(self):
        self.f.selecionar(self.t1)
        self.f.iniciar()
        self.rel.avanca(600)
        self.f.pausar()
        self.rel.avanca(300)  # pausa não conta
        self.f.retomar()
        self.rel.avanca(300)
        self.f.finalizar()
        self.f.iniciar()
        self.rel.avanca(400)
        self.f.cancelar()
        self.f.iniciar()  # em andamento
        self.rel.avanca(200)
        v = self.e.visao_geral(self.sem())
        self.assertEqual((v["total_s"], v["registros"]), (900, 1))
        self.assertEqual(SEM_DISCIPLINA, 0)


if __name__ == "__main__":
    unittest.main()
