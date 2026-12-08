import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_foco import H, Relogio
from test_nucleo import Base

D = datetime


class TestTempo(Base):
    """Contabilização do tempo de estudo por tarefa e por disciplina, períodos e histórico."""

    def setUp(self):
        super().setUp()
        self.rel = Relogio(D(2026, 12, 2, 10, 0, 0))
        self.f = self.ctx.foco
        self.f.agora = self.rel
        self.calc = self.ctx.disciplinas.criar(nome="Cálculo")
        self.fis = self.ctx.disciplinas.criar(nome="Física")
        self.t1 = self.s.criar("Lista 1", disciplina_id=self.calc)
        self.t2 = self.s.criar("Relatório", disciplina_id=self.fis)
        self.t3 = self.s.criar("Ler artigo")  # sem disciplina

    def sessao(self, quando, tarefa, modo="natural", dur=1500):
        self.rel.t = quando
        self.f.iniciar(tarefa_id=tarefa)
        self.rel.avanca(dur)
        if modo == "natural":
            return self.f.tick()
        return self.f.finalizar() if modo == "parcial" else self.f.cancelar()

    # 1-2: tempo acumulado por tarefa, em várias sessões, sem misturar tarefas
    def test_varias_sessoes_acumulam_na_mesma_tarefa_sem_misturar(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)
        self.sessao(D(2026, 12, 2, 10), self.t1)
        self.sessao(D(2026, 12, 2, 11), self.t2, "parcial", 900)
        l = {x["tarefa_id"]: x for x in self.f.tempo_por_tarefa_lista()}
        self.assertEqual((l[self.t1]["tempo_s"], l[self.t1]["sessoes"]), (3000, 2))
        self.assertEqual((l[self.t2]["tempo_s"], l[self.t2]["sessoes"], l[self.t2]["parciais"]), (900, 0, 1))
        self.assertEqual(self.f.acumulado(self.t1)["tempo_s"], 3000)
        self.assertEqual(self.f.acumulados()[self.t2]["tempo_s"], 900)

    # 3: ordenação por tempo decrescente
    def test_lista_ordenada_por_tempo_decrescente(self):
        self.sessao(D(2026, 12, 2, 9), self.t2, "parcial", 660)
        self.sessao(D(2026, 12, 2, 10), self.t1)
        self.sessao(D(2026, 12, 2, 11), self.t3, "parcial", 1000)
        self.assertEqual([x["tarefa_id"] for x in self.f.tempo_por_tarefa_lista()], [self.t1, self.t3, self.t2])

    # 4: pausa e retomada contam só o tempo focado; cancelada não conta
    def test_pausas_e_cancelada_nao_entram_no_tempo(self):
        self.rel.t = D(2026, 12, 2, 9)
        self.f.iniciar(tarefa_id=self.t1)
        self.rel.avanca(300)
        self.f.pausar()
        self.rel.avanca(3600)  # parada de uma hora: não conta
        self.f.retomar()
        self.rel.avanca(300)
        ev = self.f.finalizar()
        self.assertEqual(ev["tempo_focado_s"], 600)
        self.sessao(D(2026, 12, 2, 11), self.t1, "cancelada", 900)
        self.assertEqual(self.f.acumulado(self.t1), {"sessoes": 0, "tempo_s": 600, "parciais": 1})
        self.assertEqual(self.f.resumo(H)["tempo_hoje_s"], 600)

    # 5: concluir a sessão não conclui a tarefa; trocar de tarefa durante a sessão é bloqueado
    def test_sessao_nao_conclui_tarefa_nem_troca_silenciosamente(self):
        self.f.selecionar(self.t1)
        self.f.iniciar()
        with self.assertRaises(ValueError):
            self.f.selecionar(self.t2)
        self.rel.avanca(1500)
        self.f.tick()
        self.assertEqual(self.s.r.obter(self.t1)["status"], "a_fazer")
        self.assertEqual(self.f.historico()[0]["tarefa_id"], self.t1)

    # 6: períodos
    def test_periodos(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)  # hoje
        self.sessao(D(2026, 11, 30, 9), self.t1)  # segunda desta semana
        self.sessao(D(2026, 11, 29, 9), self.t1)  # domingo anterior (dentro de 7 dias)
        self.sessao(D(2026, 11, 25, 9), self.t1)  # fora de '7d' (começa em 26/11), dentro de '30d'
        self.sessao(D(2026, 11, 2, 9), self.t1)  # fora de '30d' (começa em 03/11)
        n = lambda p: self.f.tempo_por_tarefa_lista(periodo=p, hoje=H)[0]["tempo_s"] // 1500
        self.assertEqual([n("hoje"), n("semana"), n("7d"), n("30d"), n("tudo")], [1, 2, 3, 4, 5])
        self.assertEqual(self.f.periodo("7d", H), ("2026-11-26", H))
        self.assertEqual(self.f.periodo("semana", H), ("2026-11-30", "2026-12-06"))
        with self.assertRaises(ValueError):
            self.f.periodo("ontem")
        self.assertEqual(self.f.tempo_por_tarefa_lista(periodo="hoje", hoje="2026-12-10"), [])

    # 7: por disciplina com 'Sem disciplina' e percentuais
    def test_tempo_por_disciplina(self):
        self.sessao(D(2026, 12, 2, 9), self.t1, dur=1800)  # passou do planejado: conta só 25 min
        self.sessao(D(2026, 12, 2, 10), self.t2, "parcial", 660)
        self.sessao(D(2026, 12, 2, 11), self.t3, dur=1500)
        r = self.f.tempo_por_disciplina("hoje", H)
        self.assertEqual([(x["disciplina"], x["tempo_s"]) for x in r],
                         [("Cálculo", 1500), ("Sem disciplina", 1500), ("Física", 660)])  # t1: 1500 (limite 25 min)
        self.assertEqual(sum(x["tempo_s"] for x in r), 3660)
        self.assertEqual([x["percentual"] for x in r], [41, 41, 18])
        self.assertEqual(self.f.tempo_por_disciplina("hoje", "2026-12-20"), [])

    # 8: filtro de disciplina na lista de tarefas e no tempo por tarefa
    def test_filtro_por_disciplina(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)
        self.sessao(D(2026, 12, 2, 10), self.t2)
        self.sessao(D(2026, 12, 2, 11), self.t3)
        ids = lambda **k: [x["tarefa_id"] for x in self.f.tempo_por_tarefa_lista(**k)]
        self.assertEqual(ids(disciplina_id=self.calc), [self.t1])
        self.assertEqual(ids(disciplina_id=0), [self.t3])
        self.assertEqual([t["id"] for t in self.f.tarefas_disponiveis(disciplina_id=self.fis)], [self.t2])
        self.assertEqual([t["id"] for t in self.f.tarefas_disponiveis(disciplina_id=0)], [self.t3])
        self.assertEqual([t["id"] for t in self.f.tarefas_disponiveis(busca="Lista")], [self.t1])

    # 9: histórico com filtros e classificação
    def test_historico_filtros_e_classificacao(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)
        self.sessao(D(2026, 12, 2, 10), self.t1, "parcial", 600)
        self.sessao(D(2026, 12, 2, 11), self.t2, "cancelada", 300)
        self.sessao(D(2026, 11, 20, 9), self.t2)
        h = self.f.historico()
        self.assertEqual([x["situacao"] for x in h], ["cancelada", "interrompida", "concluida", "concluida"])
        self.assertEqual([x["tarefa_id"] for x in self.f.historico(tarefa_id=self.t1)], [self.t1, self.t1])
        self.assertEqual(len(self.f.historico(disciplina_id=self.fis)), 2)
        self.assertEqual(len(self.f.historico(periodo="hoje", hoje=H)), 3)
        self.assertEqual(len(self.f.historico(situacao="cancelada")), 1)
        self.assertEqual(len(self.f.historico(situacao="interrompida")), 1)
        self.assertEqual(len(self.f.historico(situacao="concluida")), 2)
        with self.assertRaises(ValueError):
            self.f.historico(situacao="x")
        x = h[0]
        for k in ("id", "tarefa_id", "tarefa_titulo", "disciplina_nome", "data", "inicio", "fim",
                  "duracao_planejada_s", "tempo_focado_s", "estado"):
            self.assertIn(k, x)
        self.assertEqual(self.f.obter_sessao(x["id"])["situacao"], "cancelada")
        self.assertIsNone(self.f.obter_sessao(9999))

    # 10: tarefa editada ou excluída preserva o histórico
    def test_editar_e_excluir_tarefa_preservam_registros(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)
        self.s.editar(self.t1, titulo="Lista 1 (revisada)")
        h = self.f.historico()[0]
        self.assertEqual((h["tarefa_titulo"], h["titulo_atual"]), ("Lista 1", "Lista 1 (revisada)"))
        self.assertEqual(self.f.tempo_por_tarefa_lista()[0]["titulo"], "Lista 1 (revisada)")
        self.s.excluir_definitivo(self.t1)
        h = self.f.historico()[0]
        self.assertEqual((h["tarefa_id"], h["tarefa_titulo"], h["titulo_atual"], h["tarefa_excluida"]),
                         (None, "Lista 1", "Lista 1", True))
        x = self.f.tempo_por_tarefa_lista()[0]
        self.assertEqual((x["titulo"], x["tempo_s"], x["excluida"], x["disciplina"]), ("Lista 1", 1500, True, "Cálculo"))
        self.assertEqual(self.f.tempo_por_disciplina()[0]["tempo_s"], 1500)

    # 11: mudar a disciplina da tarefa move o tempo de forma consistente nas três visões
    def test_disciplina_atual_da_tarefa_vale_em_todas_as_visoes(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)
        self.s.editar(self.t1, disciplina_id=self.fis)
        self.assertEqual([x["disciplina"] for x in self.f.tempo_por_disciplina()], ["Física"])
        self.assertEqual(len(self.f.historico(disciplina_id=self.fis)), 1)
        self.assertEqual(len(self.f.historico(disciplina_id=self.calc)), 0)
        self.assertEqual(self.f.historico()[0]["disciplina_nome"], "Cálculo")  # o registro original não muda
        self.assertEqual(self.f.historico()[0]["disciplina_atual"], "Física")

    # 12: configuração persiste e não altera sessões registradas nem a em andamento
    def test_configuracao_nao_altera_passado_nem_sessao_em_andamento(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)
        self.rel.t = D(2026, 12, 2, 10)
        self.f.iniciar(tarefa_id=self.t2)
        self.f.salvar_config(foco_min=50, pausa_curta_min=10, pausa_longa_min=30, sessoes_ate_longa=3, meta_diaria=6)
        self.assertEqual(self.f.ativa()["duracao_planejada_s"], 1500)
        self.assertEqual(self.f.historico()[-1]["duracao_planejada_s"], 1500)
        self.assertEqual(self.f.historico()[-1]["tempo_focado_s"], 1500)
        self.f.cancelar()
        self.ctx.fechar()
        self.ctx.abrir()
        self.assertEqual(self.ctx.foco.config()["foco_min"], 50)
        self.rel.t = D(2026, 12, 2, 12)
        self.ctx.foco.agora = self.rel
        self.ctx.foco.iniciar(tarefa_id=self.t1)
        self.assertEqual(self.ctx.foco.ativa()["duracao_planejada_s"], 3000)
        with self.assertRaises(ValueError):
            self.ctx.foco.salvar_config(foco_min=0)
        self.assertEqual(self.ctx.foco.config()["foco_min"], 50)

    # 13: fechar e reabrir não soma o tempo com o programa fechado nem duplica registros
    def test_fechar_e_reabrir_nao_conta_tempo_fechado_nem_duplica(self):
        self.rel.t = D(2026, 12, 2, 9)
        self.f.iniciar(tarefa_id=self.t1)
        self.rel.avanca(300)
        self.f.tick()  # sinal de vida aos 5 min
        self.rel.avanca(7200)  # programa fechado por 2 horas
        self.ctx.fechar()
        self.ctx.abrir()
        f = self.ctx.foco
        f.agora = self.rel
        r = f.ativa()  # a recuperação já rodou em Contexto.abrir()
        self.assertEqual((r["estado"], r["tempo_focado_s"]), ("paused", 300))
        self.assertIsNone(f.recuperar())  # rodar de novo não muda nada
        f.retomar()
        self.rel.avanca(60)
        f.finalizar()
        self.assertEqual(f.acumulado(self.t1)["tempo_s"], 360)
        self.assertEqual(len(f.historico()), 1)
        with self.assertRaises(ValueError):
            f.finalizar()
        self.assertEqual(len(f.historico()), 1)

    # 14: resumo (hoje/semana/meta) coerente com tempo por tarefa
    def test_resumo_bate_com_soma_por_tarefa_e_por_disciplina(self):
        self.sessao(D(2026, 12, 2, 9), self.t1)
        self.sessao(D(2026, 12, 2, 10), self.t2, "parcial", 700)
        self.sessao(D(2026, 12, 1, 10), self.t3)
        r = self.f.resumo(H)
        por_t = sum(x["tempo_s"] for x in self.f.tempo_por_tarefa_lista(periodo="semana", hoje=H))
        por_d = sum(x["tempo_s"] for x in self.f.tempo_por_disciplina("semana", H))
        self.assertEqual(r["tempo_semana_s"], por_t)
        self.assertEqual(por_t, por_d)
        self.assertEqual(sum(x["tempo_focado_s"] for x in self.f.historico(periodo="semana", hoje=H, situacao="concluida")
                             + self.f.historico(periodo="semana", hoje=H, situacao="interrompida")), por_t)
        self.assertEqual((r["sessoes_hoje"], r["tempo_hoje_s"]), (1, 2200))

    # 15: dados vazios
    def test_sem_sessoes_nada_aparece(self):
        self.assertEqual(self.f.tempo_por_tarefa_lista(), [])
        self.assertEqual(self.f.tempo_por_disciplina(), [])
        self.assertEqual(self.f.historico(), [])
        self.assertEqual(self.f.acumulados(), {})
        self.assertEqual(self.f.tarefas_com_historico(), [])
        self.assertEqual(self.f.acumulado(self.t1), {"sessoes": 0, "tempo_s": 0, "parciais": 0})

    def test_tarefas_com_historico(self):
        self.sessao(D(2026, 12, 2, 9), self.t2)
        self.sessao(D(2026, 12, 2, 10), self.t1)
        self.assertEqual(sorted(self.f.tarefas_com_historico()), sorted([(self.t1, "Lista 1"), (self.t2, "Relatório")]))


if __name__ == "__main__":
    unittest.main()
