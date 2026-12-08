import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nucleo import Base
from organizador.db.conexao import MIGRACOES, conectar

H = "2026-12-02"  # quarta-feira; semana de 30/11 a 06/12


class Relogio:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def avanca(self, s):
        self.t += timedelta(seconds=s)


class TestFoco(Base):
    def setUp(self):
        super().setUp()
        self.rel = Relogio(datetime(2026, 12, 2, 10, 0, 0))
        self.f = self.ctx.foco
        self.f.agora = self.rel
        self.disc = self.ctx.disciplinas.criar(nome="Cálculo")
        self.t = self.s.criar("Lista 1", prazo="2026-12-03", disciplina_id=self.disc)
        self.f.selecionar(self.t)

    def reabrir(self):
        self.ctx.fechar()
        self.ctx.abrir()
        self.f = self.ctx.foco
        self.f.agora = self.rel

    def completa(self, dur=1500):
        self.f.iniciar()
        self.rel.avanca(dur)
        return self.f.tick()

    def sessao(self, quando, tipo="natural", dur=1500):
        self.rel.t = quando
        self.f.iniciar(tarefa_id=self.t)
        if tipo == "natural":
            self.rel.avanca(dur)
            return self.f.tick()
        self.rel.avanca(dur)
        return self.f.finalizar() if tipo == "parcial" else self.f.cancelar()

    # --- timer e estados ---
    def test_iniciar_exige_tarefa_e_unica_sessao(self):
        self.f.iniciar()
        with self.assertRaises(ValueError):
            self.f.iniciar()
        with self.assertRaises(ValueError):
            self.f.selecionar(self.t)  # não troca de tarefa durante a sessão
        with self.assertRaises(sqlite3.IntegrityError):  # o banco também impede duas sessões ativas
            self.ctx.conn.execute("INSERT INTO sessao_foco(tarefa_titulo, estado, data, inicio, duracao_planejada_s) "
                                  "VALUES('x','paused','2026-12-02','2026-12-02 10:00:00',60)")

    def test_sem_tarefa_selecionada_nao_inicia(self):
        self.s.excluir_definitivo(self.t)
        self.assertIsNone(self.f.tarefa_selecionada())
        with self.assertRaises(ValueError):
            self.f.iniciar()

    def test_pausar_e_retomar_preservam_o_tempo(self):
        self.f.iniciar()
        self.rel.avanca(600)
        self.f.pausar()
        a = self.f.ativa()
        self.assertEqual((a["estado"], a["restante_s"]), ("paused", 900))
        self.rel.avanca(300)  # tempo pausado não conta
        self.assertEqual(self.f.ativa()["restante_s"], 900)
        self.f.retomar()
        self.rel.avanca(100)
        self.assertEqual(self.f.ativa()["restante_s"], 800)
        with self.assertRaises(ValueError):
            self.f.retomar()  # já está rodando

    def test_conclusao_natural_registra_uma_vez_e_nao_conclui_a_tarefa(self):
        self.f.iniciar()
        self.rel.avanca(1800)  # a interface ficou "ocupada": o tick chegou atrasado
        ev = self.f.tick()
        self.assertEqual((ev["estado"], ev["tempo_focado_s"], ev["concluida_naturalmente"]), ("completed", 1500, 1))
        self.assertEqual(ev["fim"], "2026-12-02 10:25:00")  # fim real, não o instante do tick
        self.assertIsNone(self.f.tick())
        self.assertIsNone(self.f.ativa())
        self.assertEqual(len(self.f.historico()), 1)
        self.assertEqual(self.s.r.obter(self.t)["status"], "a_fazer")  # tarefa não é concluída sozinha

    def test_cancelar_nao_conta(self):
        self.f.iniciar()
        self.rel.avanca(300)
        self.f.cancelar()
        r = self.f.resumo(H)
        self.assertEqual((r["sessoes_hoje"], r["tempo_hoje_s"]), (0, 0))
        self.assertEqual([x["estado"] for x in self.f.historico()], ["cancelled"])

    def test_finalizar_antes_do_fim_e_parcial(self):
        self.f.iniciar()
        self.rel.avanca(30)
        with self.assertRaises(ValueError):
            self.f.finalizar()
        self.rel.avanca(870)
        ev = self.f.finalizar()
        self.assertEqual((ev["estado"], ev["concluida_naturalmente"], ev["tempo_focado_s"]), ("completed", 0, 900))
        r = self.f.resumo(H)
        self.assertEqual((r["sessoes_hoje"], r["tempo_hoje_s"]), (0, 900))  # tempo conta, sessão não

    def test_reiniciar(self):
        self.f.iniciar()
        self.rel.avanca(400)
        self.f.reiniciar()
        self.assertEqual(self.f.ativa()["restante_s"], 1500)

    # --- recuperação e persistência ---
    def test_recuperacao_nao_soma_tempo_com_programa_fechado(self):
        self.f.iniciar()
        self.rel.avanca(20)
        self.f.tick()  # grava sinal de vida
        self.rel.avanca(5000)  # programa fechado
        self.f.recuperar()
        a = self.f.ativa()
        self.assertEqual((a["estado"], a["decorrido_s"]), ("paused", 20))
        self.f.retomar()
        self.rel.avanca(10)
        self.assertEqual(self.f.ativa()["decorrido_s"], 30)

    def test_recuperacao_apos_reabrir(self):
        self.f.iniciar()
        self.rel.avanca(1400)
        self.f.tick()
        self.rel.avanca(400)
        self.reabrir()  # Contexto.abrir() chama recuperar()
        self.assertEqual((self.f.ativa()["estado"], self.f.ativa()["decorrido_s"]), ("paused", 1400))

    def test_persistencia_de_historico_config_e_selecao(self):
        self.completa()
        self.f.salvar_config(foco_min=30, meta_diaria=6)
        self.reabrir()
        self.assertEqual(len(self.f.historico()), 1)
        self.assertEqual((self.f.config()["foco_min"], self.f.config()["meta_diaria"], self.f.config()["pausa_curta_min"]), (30, 6, 5))
        self.assertEqual(self.f.tarefa_selecionada()["id"], self.t)

    def test_config_invalida_nao_grava_nada(self):
        with self.assertRaises(ValueError):
            self.f.salvar_config(foco_min=45, pausa_curta_min=0)
        self.assertEqual(self.f.config()["foco_min"], 25)

    def test_historico_independe_da_tarefa(self):
        self.completa()
        self.s.editar(self.t, titulo="Outro nome")
        self.assertEqual(self.f.historico()[0]["tarefa_titulo"], "Lista 1")
        self.s.excluir_definitivo(self.t)
        h = self.f.historico()[0]
        self.assertEqual((h["tarefa_id"], h["tarefa_titulo"], h["disciplina_nome"]), (None, "Lista 1", "Cálculo"))

    # --- integração com as tarefas ---
    def test_sessao_vinculada_a_tarefa_original_sem_duplicar(self):
        antes = len(self.s.listar())
        ev = self.completa()
        self.assertEqual((ev["tarefa_id"], ev["disciplina_id"]), (self.t, self.disc))
        self.assertEqual(len(self.s.listar()), antes)
        self.assertEqual(self.f.tempo_por_tarefa(self.t), 1500)
        self.s.concluir(self.t)  # ação independente, confirmada pelo usuário
        self.assertEqual(self.s.r.obter(self.t)["status"], "concluida")

    def test_tarefas_disponiveis_e_selecao(self):
        self.s.criar("Feita", status="concluida")
        self.s.criar("Cancelada", status="cancelada")
        titulos = lambda **k: {t["titulo"] for t in self.f.tarefas_disponiveis(**k)}
        self.assertEqual(titulos(), {"Lista 1"})
        self.assertEqual(titulos(incluir_concluidas=True), {"Lista 1", "Feita"})
        self.assertEqual(titulos(busca="fei", incluir_concluidas=True), {"Feita"})
        canc = [t for t in self.s.listar(status="cancelada")][0]["id"]
        with self.assertRaises(ValueError):
            self.f.selecionar(canc)

    def test_tarefa_selecionada_reflete_edicoes(self):
        self.s.editar(self.t, titulo="Renomeada", prioridade="alta")
        t = self.f.tarefa_selecionada()
        self.assertEqual((t["titulo"], t["prioridade"]), ("Renomeada", "alta"))

    # --- estatísticas ---
    def test_resumo_semanal_e_dados_do_grafico(self):
        D = datetime
        self.sessao(D(2026, 11, 29, 10), "natural")  # semana anterior (domingo)
        self.sessao(D(2026, 12, 1, 9), "natural")
        self.sessao(D(2026, 12, 2, 9), "natural")
        self.sessao(D(2026, 12, 2, 10), "natural")
        self.sessao(D(2026, 12, 2, 11), "parcial", 600)
        self.sessao(D(2026, 12, 2, 12), "cancelada", 300)
        r = self.f.resumo(H)
        self.assertEqual((r["sessoes_hoje"], r["tempo_hoje_s"]), (2, 3600))
        self.assertEqual((r["sessoes_semana"], r["tempo_semana_s"]), (3, 5100))
        self.assertEqual((r["meta_diaria"], r["progresso_meta"]), (4, 50))
        self.assertEqual([d["sessoes"] for d in r["serie"]], [0, 1, 2, 0, 0, 0, 0])
        self.assertEqual([d["tempo_s"] for d in r["serie"]], [0, 1500, 3600, 0, 0, 0, 0])
        self.assertEqual(self.f.por_disciplina("2026-11-30", "2026-12-06"),
                         [{"disciplina": "Cálculo", "sessoes": 3, "tempo_s": 5100}])
        self.assertEqual(len(self.f.historico()), 6)
        self.assertEqual(len(self.f.historico(disciplina_id=self.disc + 99)), 0)

    def test_pausas_nao_entram_nas_estatisticas_e_pausa_longa(self):
        self.f.iniciar("pausa_curta")
        self.rel.avanca(301)
        self.assertEqual(self.f.tick()["tipo"], "pausa_curta")
        r = self.f.resumo(H)
        self.assertEqual((r["sessoes_hoje"], r["tempo_hoje_s"]), (0, 0))
        self.assertEqual(self.f.historico(), [])
        for h in (9, 10, 11):
            self.sessao(datetime(2026, 12, 2, h))
        self.assertEqual(self.f.sugerir_pausa(H), "pausa_curta")  # 3 sessões
        self.sessao(datetime(2026, 12, 2, 12))
        self.assertEqual(self.f.sugerir_pausa(H), "pausa_longa")  # 4ª sessão


class TestMigracao4(unittest.TestCase):
    def test_v3_para_v4_preserva_dados(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"
            c = sqlite3.connect(db)
            c.executescript("".join((MIGRACOES / f).read_text(encoding="utf-8") for f in
                                    ("001_inicial.sql", "002_hora_tarefa.sql", "003_status_desde.sql")) + "PRAGMA user_version=3;")
            c.execute("INSERT INTO tarefa(titulo, prazo) VALUES('Velha','2026-12-01')")
            c.commit()
            c.close()
            c = conectar(db)
            self.assertEqual(c.execute("SELECT titulo FROM tarefa").fetchone()[0], "Velha")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM sessao_foco").fetchone()[0], 0)
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
            c.close()
            self.assertTrue((Path(d) / "t.db.pre-v3.bak").exists())


if __name__ == "__main__":
    unittest.main()
