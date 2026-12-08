import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_foco import Relogio
from test_nucleo import Base


class TestIntegracao(Base):
    def setUp(self):
        super().setUp()
        self.rel = Relogio(datetime(2026, 12, 2, 10, 0, 0))
        self.f = self.ctx.foco
        self.f.agora = self.rel
        self.disc = self.ctx.disciplinas.criar(nome="Cálculo I")
        self.t = self.s.criar("Estudar Cálculo", prazo="2026-12-02", prioridade="alta", disciplina_id=self.disc)
        self.eventos = []
        for e in ("tarefa_alterada", "sessao_alterada", "tarefa_selecionada"):
            self.ctx.eventos.ouvir(e, lambda ev, d: self.eventos.append((ev, d.get("tipo"))))

    def sessao(self, tarefa=None, dur=1500):
        self.f.iniciar(tarefa_id=tarefa or self.t)
        self.rel.avanca(dur)
        return self.f.tick()

    # --- Minha Semana -> Foco ---
    def test_encaminhar_seleciona_a_mesma_tarefa_sem_duplicar(self):
        antes = len(self.s.listar())
        self.f.selecionar(self.t)
        self.assertEqual(self.f.tarefa_selecionada()["id"], self.t)
        ev = self.sessao()
        self.assertEqual((ev["tarefa_id"], ev["disciplina_id"]), (self.t, self.disc))
        self.assertEqual(len(self.s.listar()), antes)

    def test_iniciar_direto_pelo_id(self):  # "Iniciar foco agora" na Minha Semana
        self.f.selecionar(self.t)
        self.f.iniciar(tarefa_id=self.t)
        self.assertEqual(self.f.ativa()["tarefa_id"], self.t)

    # --- dados atuais, sem cópia ---
    def test_foco_reflete_edicoes_da_tarefa(self):
        self.f.selecionar(self.t)
        outra = self.ctx.disciplinas.criar(nome="Programação")
        self.s.editar(self.t, titulo="Cálculo Diferencial", prioridade="baixa", prazo="2026-12-05", hora="14:00", disciplina_id=outra)
        c = self.f.tarefa_contexto(self.t)
        self.assertEqual((c["tarefa"]["titulo"], c["tarefa"]["prioridade"], c["tarefa"]["prazo"], c["tarefa"]["hora"],
                          c["disciplina"]["nome"], c["situacao"]), ("Cálculo Diferencial", "baixa", "2026-12-05", "14:00", "Programação", "ok"))

    # --- sincronização de status ---
    def test_concluir_e_reabrir_refletem_na_lista_do_foco(self):
        self.f.selecionar(self.t)
        self.s.concluir(self.t)
        self.assertEqual(self.f.tarefas_disponiveis(), [])
        self.assertEqual([x["id"] for x in self.f.tarefas_disponiveis(incluir_concluidas=True)], [self.t])
        self.assertEqual(self.f.tarefa_contexto(self.t)["situacao"], "concluida")
        self.assertEqual(self.f.tarefa_selecionada()["id"], self.t)  # seleção preservada e sinalizada como concluída
        self.s.reabrir(self.t)
        self.assertEqual([x["id"] for x in self.f.tarefas_disponiveis()], [self.t])
        self.assertEqual(self.f.tarefa_contexto(self.t)["situacao"], "ok")

    def test_fim_da_sessao_nao_conclui_tarefa_e_conclusao_preserva_historico(self):
        self.sessao()
        self.assertEqual(self.s.r.obter(self.t)["status"], "a_fazer")
        self.s.concluir(self.t)  # ação independente (botão "Concluir tarefa" do Foco ou checkbox da Semana)
        self.assertEqual(self.f.acumulado(self.t), {"sessoes": 1, "tempo_s": 1500, "parciais": 0})
        self.assertEqual(len(self.f.historico()), 1)

    # --- sessão em andamento nunca é interrompida em silêncio ---
    def test_concluir_a_tarefa_durante_a_sessao_nao_interrompe(self):
        self.f.selecionar(self.t)
        self.f.iniciar()
        self.rel.avanca(300)
        self.s.concluir(self.t)
        a = self.f.ativa()
        self.assertEqual((a["estado"], a["restante_s"], a["tarefa_id"]), ("running", 1200, self.t))
        self.assertEqual(self.f.tarefa_contexto(a["tarefa_id"])["situacao"], "concluida")
        self.rel.avanca(1200)
        self.assertEqual(self.f.tick()["tarefa_id"], self.t)

    def test_excluir_a_tarefa_durante_a_sessao(self):
        self.f.selecionar(self.t)
        self.f.iniciar()
        self.s.lixeira(self.t)  # exclusão lógica: referência segue válida, situação = excluída
        a = self.f.ativa()
        self.assertEqual((a["estado"], self.f.tarefa_contexto(a["tarefa_id"])["situacao"]), ("running", "excluida"))
        self.rel.avanca(1500)
        ev = self.f.tick()
        self.assertEqual((ev["estado"], ev["tarefa_titulo"]), ("completed", "Estudar Cálculo"))

    def test_exclusao_definitiva_preserva_historico_e_estatisticas(self):
        self.f.selecionar(self.t)
        self.sessao()
        self.s.excluir_definitivo(self.t)
        self.assertIsNone(self.f.tarefa_selecionada())
        self.assertTrue(self.f.selecao_invalida())
        h = self.f.historico()[0]
        self.assertEqual((h["tarefa_id"], h["tarefa_titulo"]), (None, "Estudar Cálculo"))
        self.assertEqual(self.f.resumo("2026-12-02")["sessoes_hoje"], 1)
        self.assertEqual(self.f.tempo_por_tarefa_lista()[0]["titulo"], "Estudar Cálculo")
        self.assertEqual(self.f.tarefa_contexto(self.t)["situacao"], "excluida")
        self.f.limpar_selecao()
        self.assertFalse(self.f.selecao_invalida())

    def test_selecao_invalida_apos_lixeira(self):
        self.f.selecionar(self.t)
        self.s.lixeira(self.t)
        self.assertEqual(self.f.tarefas_disponiveis(), [])
        self.assertTrue(self.f.selecao_invalida())
        self.s.restaurar(self.t)
        self.assertFalse(self.f.selecao_invalida())

    # --- tempo acumulado por tarefa (sempre do histórico) ---
    def test_tempo_acumulado_por_tarefa(self):
        b = self.s.criar("Relatório de laboratório")
        c = self.s.criar("Revisar ponteiros em C")
        for tarefa, n in ((self.t, 3), (b, 2), (c, 1)):
            for _ in range(n):
                self.sessao(tarefa)
        self.f.iniciar(tarefa_id=c)  # sessão cancelada não entra
        self.rel.avanca(200)
        self.f.cancelar()
        lista = [(x["titulo"], x["sessoes"], x["tempo_s"] // 60) for x in self.f.tempo_por_tarefa_lista()]
        self.assertEqual(lista, [("Estudar Cálculo", 3, 75), ("Relatório de laboratório", 2, 50), ("Revisar ponteiros em C", 1, 25)])
        self.s.editar(self.t, titulo="Cálculo renomeado")  # editar não perde tempo e mostra o título atual
        self.assertEqual(self.f.tempo_por_tarefa_lista()[0]["titulo"], "Cálculo renomeado")
        self.assertEqual(self.f.acumulado(self.t)["tempo_s"], 4500)

    # --- navegação / múltiplas alterações ---
    def test_navegar_e_editar_durante_o_timer(self):
        self.f.selecionar(self.t)
        self.f.iniciar()
        self.rel.avanca(400)
        self.s.criar("Outra tarefa")
        self.s.editar(self.t, prioridade="media")
        self.s.adiar(self.t, 1)
        self.rel.avanca(100)
        self.assertEqual((self.f.ativa()["restante_s"], self.f.ativa()["estado"]), (1000, "running"))
        self.assertEqual(self.s.r.obter(self.t)["prazo"], "2026-12-03")

    def test_consistencia_sem_duplicatas_apos_varias_alteracoes(self):
        n = len(self.s.listar())
        for _ in range(3):
            self.sessao()
        self.s.concluir(self.t); self.s.reabrir(self.t); self.s.concluir(self.t)
        self.assertEqual((len(self.s.listar()), len(self.f.historico())), (n, 3))
        r = self.f.resumo("2026-12-02")
        self.assertEqual((r["sessoes_hoje"], self.f.acumulado(self.t)["sessoes"]), (3, 3))

    # --- eventos entre abas ---
    def test_eventos_de_tarefas_e_sessoes(self):
        self.s.criar("Nova")
        self.s.editar(self.t, titulo="X")
        self.s.concluir(self.t)
        self.s.reabrir(self.t)
        self.s.lixeira(self.t)
        self.s.restaurar(self.t)
        self.f.selecionar(self.t)
        self.f.iniciar(); self.f.pausar(); self.f.retomar(); self.f.cancelar()
        self.assertEqual(self.eventos, [
            ("tarefa_alterada", "criada"), ("tarefa_alterada", "editada"), ("tarefa_alterada", "concluida"),
            ("tarefa_alterada", "reaberta"), ("tarefa_alterada", "excluida"), ("tarefa_alterada", "restaurada"),
            ("tarefa_selecionada", None), ("sessao_alterada", "iniciada"), ("sessao_alterada", "pausada"),
            ("sessao_alterada", "retomada"), ("sessao_alterada", "cancelada")])

    def test_conclusao_natural_emite_um_unico_evento_e_versao_muda(self):
        self.f.selecionar(self.t)
        v = self.ctx.eventos.versao
        self.sessao()
        self.assertEqual([e for e in self.eventos if e[0] == "sessao_alterada" and e[1] == "concluida"],
                         [("sessao_alterada", "concluida")])
        self.assertGreater(self.ctx.eventos.versao, v)
        self.f.tick(); self.f.tick()  # ticks seguintes (sem sessão) não geram eventos
        self.assertEqual(len([e for e in self.eventos if e[1] == "concluida" and e[0] == "sessao_alterada"]), 1)

    def test_barramento_sobrevive_ao_reabrir(self):
        eventos = self.ctx.eventos
        self.ctx.fechar(); self.ctx.abrir()
        self.assertIs(self.ctx.eventos, eventos)
        n = len(self.eventos)
        self.ctx.tarefas.criar("Depois de reabrir")
        self.assertEqual(len(self.eventos), n + 1)


class TestTimerCompartilhado(Base):
    """Quem inicia o foco (menu dos cartões da Minha Semana ou a aba Foco) usa o MESMO FocoServico: um timer só."""

    def setUp(self):
        super().setUp()
        self.rel = Relogio(datetime(2026, 12, 2, 10, 0, 0))
        self.f = self.ctx.foco
        self.f.agora = self.rel
        self.t = self.s.criar("Estudar", prazo="2026-12-02")

    def test_um_unico_timer_para_as_duas_telas(self):
        self.f.selecionar(self.t)
        self.f.iniciar(tarefa_id=self.t)  # iniciado pelo menu "Iniciar foco agora" da Minha Semana
        with self.assertRaises(ValueError):
            self.f.iniciar()  # a aba Foco não consegue abrir um segundo timer
        self.rel.avanca(300)
        self.f.pausar()  # pausado na aba Foco: o mesmo estado vale para todo o app
        self.assertEqual((self.f.ativa()["estado"], self.f.ativa()["restante_s"]), ("paused", 1200))
        self.f.retomar()
        self.rel.avanca(1200)
        self.assertIsNotNone(self.f.tick())
        self.assertEqual((self.f.ativa(), len(self.f.historico())), (None, 1))

    def test_configuracao_nao_altera_sessao_em_andamento(self):
        self.f.selecionar(self.t)
        self.f.iniciar()
        self.f.salvar_config(foco_min=50)  # diálogo de configuração do Foco
        self.assertEqual(self.f.ativa()["duracao_planejada_s"], 1500)
        self.f.cancelar()
        self.f.iniciar()
        self.assertEqual(self.f.ativa()["duracao_planejada_s"], 3000)

    def test_pular_pausa_nao_gera_registro_de_estudo(self):
        self.f.iniciar("pausa_curta")
        self.rel.avanca(60)
        self.f.cancelar()  # "Pular pausa"
        self.assertEqual((self.f.historico(), self.f.resumo("2026-12-02")["tempo_hoje_s"]), ([], 0))
        self.assertIsNone(self.f.ativa())


if __name__ == "__main__":
    unittest.main()
