import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_foco import H, Relogio
from test_nucleo import Base
from organizador.db.conexao import MIGRACOES, conectar

D = datetime


class TestModos(Base):
    def setUp(self):
        super().setUp()
        self.rel = Relogio(D(2026, 12, 2, 9))
        self.f = self.ctx.foco
        self.f.agora = self.rel
        self.calc = self.ctx.disciplinas.criar(nome="Cálculo I")
        self.t = self.s.criar("Estudar para cálculo", disciplina_id=self.calc, prazo="2026-12-09")
        self.f.selecionar(self.t)

    # --- cronômetro livre ---
    def test_livre_conta_para_frente_sem_terminar_sozinho(self):
        self.f.definir_modo("livre")
        self.f.iniciar()
        self.rel.avanca(3 * 3600 + 5)  # 3 h: um pomodoro já teria acabado há muito
        self.assertIsNone(self.f.tick())
        a = self.f.ativa()
        self.assertEqual((a["modo"], a["decorrido_s"], a["exibir_s"], a["restante_s"]), ("livre", 10805, 10805, None))
        self.assertEqual(a["estado"], "running")

    def test_livre_pausa_nao_conta_e_finalizar_salva_como_sessao_completa(self):
        self.f.definir_modo("livre")
        self.f.iniciar()
        self.rel.avanca(600)
        self.f.pausar()
        self.rel.avanca(1800)  # pausa de 30 min
        self.assertEqual(self.f.ativa()["pausa_s"], 1800)
        self.f.retomar()
        self.rel.avanca(300)
        ev = self.f.finalizar()
        self.assertEqual((ev["tempo_focado_s"], ev["tempo_pausa_s"], ev["modo"], ev["origem"]), (900, 1800, "livre", "cronometro"))
        self.assertEqual(self.f.acumulado(self.t), {"sessoes": 1, "tempo_s": 900, "parciais": 0})
        self.assertEqual(self.s.r.obter(self.t)["status"], "a_fazer")  # não conclui a tarefa
        self.assertEqual(self.f.historico()[0]["situacao"], "concluida")

    def test_finalizar_pausado_soma_a_pausa_em_curso_e_menos_de_1_min_pede_descarte(self):
        self.f.definir_modo("livre")
        self.f.iniciar()
        self.rel.avanca(30)
        with self.assertRaises(ValueError):
            self.f.finalizar()
        self.rel.avanca(90)
        self.f.pausar()
        self.rel.avanca(100)
        ev = self.f.finalizar()
        self.assertEqual((ev["tempo_focado_s"], ev["tempo_pausa_s"], ev["estado"]), (120, 100, "completed"))

    def test_livre_cancelar_descarta(self):
        self.f.definir_modo("livre")
        self.f.iniciar()
        self.rel.avanca(600)
        self.f.cancelar()
        self.assertEqual(self.f.acumulado(self.t)["tempo_s"], 0)
        self.assertEqual(self.f.historico()[0]["situacao"], "cancelada")

    def test_livre_recuperacao_ao_reabrir_nao_soma_tempo_fechado(self):
        self.f.definir_modo("livre")
        self.rel.t = D(2026, 12, 2, 9)
        self.f.iniciar()
        self.rel.avanca(400)
        self.f.tick()
        self.rel.avanca(5 * 3600)
        self.ctx.fechar()
        self.ctx.abrir()
        f = self.ctx.foco
        f.agora = self.rel
        a = f.ativa()
        self.assertEqual((a["estado"], a["decorrido_s"], a["modo"]), ("paused", 400, "livre"))
        f.retomar()
        self.rel.avanca(60)
        self.assertEqual(f.finalizar()["tempo_focado_s"], 460)
        self.assertEqual(len(f.historico()), 1)

    # --- pomodoro continua igual ---
    def test_pomodoro_regressivo_conclui_e_intervalo_nao_conta(self):
        self.assertEqual(self.f.modo(), "pomodoro")
        self.f.iniciar()
        self.rel.avanca(1500)
        self.assertEqual(self.f.tick()["concluida_naturalmente"], 1)
        self.f.iniciar("pausa_curta")
        self.assertEqual(self.f.ativa()["modo"], "pomodoro")
        self.rel.avanca(300)
        self.f.tick()
        self.assertEqual(self.f.resumo(H)["tempo_hoje_s"], 1500)
        c = self.f.ciclo(H)
        self.assertEqual((c["atual"], c["total"], c["feitas"]), (2, 4, 1))

    def test_ciclo_volta_ao_inicio_e_sugere_pausa_longa(self):
        for h in (9, 10, 11, 12):
            self.rel.t = D(2026, 12, 2, h)
            self.f.iniciar()
            self.rel.avanca(1500)
            self.f.tick()
        self.assertEqual(self.f.sugerir_pausa(H), "pausa_longa")
        self.assertEqual(self.f.ciclo(H)["atual"], 1)

    def test_modo_persiste_e_nao_troca_durante_sessao(self):
        self.f.definir_modo("livre")
        self.ctx.fechar()
        self.ctx.abrir()
        self.assertEqual(self.ctx.foco.modo(), "livre")
        self.ctx.foco.agora = self.rel
        self.ctx.foco.iniciar()
        with self.assertRaises(ValueError):
            self.ctx.foco.definir_modo("pomodoro")
        with self.assertRaises(ValueError):
            self.ctx.foco.definir_modo("x")

    # --- estudo por disciplina ---
    def test_estudo_direto_na_disciplina_sem_criar_tarefa(self):
        n = self.s.r.c.execute("SELECT COUNT(*) FROM tarefa").fetchone()[0]
        self.f.selecionar_disciplina(self.calc)
        self.assertIsNone(self.f.tarefa_selecionada())
        self.assertEqual(self.f.disciplina_selecionada()["id"], self.calc)
        self.f.iniciar()
        a = self.f.ativa()
        self.assertEqual((a["alvo"], a["tarefa_id"], a["disciplina_id"]), ("disciplina", None, self.calc))
        with self.assertRaises(ValueError):
            self.f.selecionar_disciplina(self.calc)  # não troca durante a sessão
        self.rel.avanca(1500)
        self.f.tick()
        self.assertEqual(self.s.r.c.execute("SELECT COUNT(*) FROM tarefa").fetchone()[0], n)
        d = self.f.tempo_por_disciplina("tudo", H)[0]
        self.assertEqual((d["disciplina"], d["tempo_s"]), ("Cálculo I", 1500))
        x = self.f.tempo_por_tarefa_lista()[0]
        self.assertEqual((x["titulo"], x["excluida"], x["tarefa_id"]), ("Estudo: Cálculo I", False, None))
        self.assertEqual(self.f.tempo_disciplina(self.calc), {"tempo_s": 1500, "sessoes": 1})

    def test_selecao_e_exclusiva_e_recentes(self):
        self.f.selecionar_disciplina(self.calc)
        self.f.selecionar(self.t)
        self.assertIsNone(self.f.disciplina_selecionada())
        self.f.iniciar()
        self.rel.avanca(1500)
        self.f.tick()
        self.f.selecionar_disciplina(self.calc)
        self.rel.t = D(2026, 12, 2, 11)
        self.f.iniciar()
        self.rel.avanca(1500)
        self.f.tick()
        r = self.f.recentes()
        self.assertEqual([x["alvo"] for x in r], ["disciplina", "tarefa"])
        self.s.excluir_definitivo(self.t)
        self.assertEqual([x["alvo"] for x in self.f.recentes()], ["disciplina"])
        with self.assertRaises(ValueError):
            self.f.selecionar_disciplina(9999)

    def test_sem_alvo_nao_inicia(self):
        self.f.limpar_selecao()
        with self.assertRaises(ValueError):
            self.f.iniciar()

    # --- registro manual ---
    def test_registro_manual_por_duracao_e_por_horario(self):
        a = self.f.registrar_manual(tarefa_id=self.t, data="2026-12-01", duracao_s=5400, observacoes="  livro cap. 3 ")
        b = self.f.registrar_manual(disciplina_id=self.calc, data="2026-12-02", inicio="14:00", fim="15:30")
        ha, hb = self.f.obter_sessao(a), self.f.obter_sessao(b)
        self.assertEqual((ha["origem"], ha["modo"], ha["situacao"], ha["tempo_focado_s"], ha["observacoes"]),
                         ("manual", "manual", "manual", 5400, "livro cap. 3"))
        self.assertEqual((hb["tempo_focado_s"], hb["inicio"], hb["fim"], hb["alvo"]), (5400, "2026-12-02 14:00:00", "2026-12-02 15:30:00", "disciplina"))
        self.assertEqual(self.f.acumulado(self.t), {"sessoes": 0, "tempo_s": 5400, "parciais": 0})  # manual não é "interrompida"
        self.assertEqual(self.f.resumo(H)["tempo_hoje_s"], 5400)
        self.assertEqual(self.f.resumo(H)["sessoes_hoje"], 0)  # não infla a meta de sessões
        self.assertEqual(self.f.tempo_disciplina(self.calc)["tempo_s"], 10800)
        self.assertEqual(len(self.f.historico(situacao="manual")), 2)
        self.assertEqual(self.f.tempo_por_tarefa_lista()[0]["manuais"], 1)

    def test_registro_manual_valida(self):
        ok = dict(tarefa_id=self.t, data="2026-12-01")
        casos = [dict(duracao_s=0), dict(duracao_s=-5), dict(duracao_s=25 * 3600), dict(duracao_s=None),
                 dict(inicio="10:00", fim="09:00"), dict(inicio="10:00", fim="10:00"), dict(inicio="10:00"),
                 dict(inicio="25:00", fim="26:00"), dict(duracao_s=60, data="2026-12-03"), dict(duracao_s=60, data="x")]
        for c in casos:
            with self.assertRaises(ValueError, msg=str(c)):
                self.f.registrar_manual(**{**ok, **c})
        with self.assertRaises(ValueError):
            self.f.registrar_manual(duracao_s=60)  # sem alvo
        with self.assertRaises(ValueError):
            self.f.registrar_manual(tarefa_id=self.t, disciplina_id=self.calc, duracao_s=60)
        with self.assertRaises(ValueError):
            self.f.registrar_manual(tarefa_id=9999, duracao_s=60)
        self.assertEqual(self.f.historico(), [])

    def test_registro_manual_identico_e_rejeitado_e_permanece_apos_reabrir(self):
        self.f.registrar_manual(tarefa_id=self.t, data="2026-12-02", duracao_s=600)
        with self.assertRaises(ValueError):
            self.f.registrar_manual(tarefa_id=self.t, data="2026-12-02", duracao_s=600)
        self.f.registrar_manual(tarefa_id=self.t, data="2026-12-02", duracao_s=601)  # outro valor: aceito
        self.ctx.fechar()
        self.ctx.abrir()
        self.assertEqual(len(self.ctx.foco.historico()), 2)

    def test_manual_emite_evento_e_nao_conclui_tarefa(self):
        vistos = []
        self.ctx.eventos.ouvir("sessao_alterada", lambda ev, d: vistos.append(d["tipo"]))
        self.f.registrar_manual(tarefa_id=self.t, data="2026-12-02", duracao_s=600)
        self.assertEqual(vistos, ["manual"])
        self.assertEqual(self.s.r.obter(self.t)["status"], "a_fazer")

    def test_apenas_uma_sessao_ativa_entre_modos(self):
        self.f.iniciar()
        with self.assertRaises(ValueError):
            self.f.iniciar(modo="livre")
        with self.assertRaises(ValueError):
            self.f.iniciar("pausa_curta")


class TestMigracao7(unittest.TestCase):
    def test_sessoes_antigas_preservadas_com_padroes(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"
            c = sqlite3.connect(db)
            c.executescript("".join((MIGRACOES / f).read_text(encoding="utf-8") for f in
                                    ("001_inicial.sql", "002_hora_tarefa.sql", "003_status_desde.sql", "004_foco.sql",
                                     "005_calendario.sql", "006_tipo_tarefa.sql")) + "PRAGMA user_version=6;")
            c.execute("INSERT INTO sessao_foco(tarefa_titulo, estado, data, inicio, fim, duracao_planejada_s, tempo_focado_s, "
                      "concluida_naturalmente) VALUES('Velha','completed','2026-11-01','2026-11-01 10:00:00','2026-11-01 10:25:00',1500,1500,1)")
            c.execute("INSERT INTO sessao_foco(tarefa_titulo, estado, data, inicio, duracao_planejada_s) VALUES('Ativa','paused','2026-11-02','2026-11-02 10:00:00',1500)")
            c.commit()
            c.close()
            c = conectar(db)
            r = [dict(x) for x in c.execute("SELECT * FROM sessao_foco ORDER BY id")]
            self.assertEqual([(x["tarefa_titulo"], x["tempo_focado_s"], x["modo"], x["origem"], x["alvo"], x["tempo_pausa_s"]) for x in r],
                             [("Velha", 1500, "pomodoro", "cronometro", "tarefa", 0), ("Ativa", 0, "pomodoro", "cronometro", "tarefa", 0)])
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
            with self.assertRaises(sqlite3.IntegrityError):  # ainda só uma sessão ativa
                c.execute("INSERT INTO sessao_foco(tarefa_titulo, estado, data, inicio) VALUES('x','running','2026-11-02','2026-11-02 11:00:00')")
            c.execute("INSERT INTO sessao_foco(tarefa_titulo, estado, data, inicio, duracao_planejada_s) VALUES('livre','completed','2026-11-02','2026-11-02 11:00:00',0)")
            c.close()
            self.assertTrue((Path(d) / "t.db.pre-v6.bak").exists())


if __name__ == "__main__":
    unittest.main()
