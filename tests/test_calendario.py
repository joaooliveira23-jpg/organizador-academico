import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_foco import Relogio
from test_nucleo import Base
from organizador.db.conexao import MIGRACOES, conectar
from organizador.servicos.calendario_servico import deslocar_mes


class TestCalendario(Base):
    def setUp(self):
        super().setUp()
        self.rel = Relogio(datetime(2026, 12, 2, 10, 0, 0))  # quarta-feira
        self.cal = self.ctx.calendario
        self.cal.agora = self.rel
        self.d1 = self.ctx.disciplinas.criar(nome="Cálculo")
        self.d2 = self.ctx.disciplinas.criar(nome="Programação")
        self.t_hoje = self.s.criar("T-hoje", prazo="2026-12-02", hora="09:00", disciplina_id=self.d1)
        self.t_amanha = self.s.criar("T-amanha", prazo="2026-12-03", disciplina_id=self.d1)
        self.t_fim = self.s.criar("T-fim-ano", prazo="2026-12-31", disciplina_id=self.d2)
        self.eventos = []
        self.ctx.eventos.ouvir("evento_alterado", lambda ev, d: self.eventos.append(d["tipo"]))

    def titulos(self, itens):
        return [i["titulo"] for i in itens]

    # --- categorias e CRUD ---
    def test_categorias_estruturadas(self):
        self.assertEqual([c["chave"] for c in self.cal.categorias()],
                         ["prova", "entrega", "academico", "reuniao", "aula", "pessoal", "feriado", "outro"])

    def test_crud_de_evento(self):
        e = self.cal.criar_evento("Prova de Cálculo", "2026-12-10", "prova", hora_inicio="14:00", hora_fim="16:00",
                                  disciplina_id=self.d1, local="Sala 3", descricao="Cap. 1 a 4")
        ev = self.cal.obter_evento(e)
        self.assertEqual((ev["titulo"], ev["categoria_nome"], ev["hora_fim"], ev["local"]), ("Prova de Cálculo", "Provas e avaliações", "16:00", "Sala 3"))
        self.cal.editar_evento(e, data="2026-12-11", categoria="entrega")
        ev = self.cal.obter_evento(e)
        self.assertEqual((ev["data"], ev["categoria"], ev["titulo"]), ("2026-12-11", "entrega", "Prova de Cálculo"))
        self.assertEqual(self.titulos(self.cal.dia("2026-12-11")), ["Prova de Cálculo"])
        self.assertEqual(self.cal.dia("2026-12-10"), [])  # saiu do dia antigo
        self.cal.excluir_evento(e)
        self.assertIsNone(self.cal.obter_evento(e))
        with self.assertRaises(ValueError):
            self.cal.excluir_evento(e)
        self.assertEqual(self.eventos, ["criado", "editado", "excluido"])

    def test_validacoes(self):
        for kw in ({"titulo": "  ", "data": "2026-12-10"}, {"titulo": "x", "data": "10/12/2026"},
                   {"titulo": "x", "data": "2026-12-10", "hora_inicio": "25:00"},
                   {"titulo": "x", "data": "2026-12-10", "hora_fim": "10:00"},
                   {"titulo": "x", "data": "2026-12-10", "hora_inicio": "10:00", "hora_fim": "09:00"},
                   {"titulo": "x", "data": "2026-12-10", "categoria": "inexistente"},
                   {"titulo": "x", "data": "2026-12-10", "disciplina_id": 999}):
            with self.assertRaises(ValueError, msg=str(kw)):
                self.cal.criar_evento(**kw)
        e = self.cal.criar_evento("ok", "2026-12-10", hora_inicio="10:00", hora_fim="11:00")
        with self.assertRaises(ValueError):
            self.cal.editar_evento(e, hora_inicio="12:00")  # início depois do término existente
        self.assertEqual(self.cal.obter_evento(e)["hora_inicio"], "10:00")  # nada foi gravado
        self.assertEqual(self.cal.eventos_periodo("2026-01-01", "2026-12-31")[0]["titulo"], "ok")

    def test_persistencia_apos_reabrir(self):
        e = self.cal.criar_evento("Reunião", "2026-12-05", "reuniao")
        self.ctx.fechar()
        self.ctx.abrir()
        self.cal = self.ctx.calendario
        self.cal.agora = self.rel
        self.assertEqual(self.cal.obter_evento(e)["titulo"], "Reunião")
        self.assertEqual(len(self.cal.eventos_periodo("2026-12-01", "2026-12-31")), 1)

    # --- integração com as tarefas (sem cópias) ---
    def test_tarefa_aparece_e_acompanha_alteracoes(self):
        n = self.ctx.conn.execute("SELECT COUNT(*) FROM tarefa").fetchone()[0]
        it = [i for i in self.cal.dia("2026-12-03")][0]
        self.assertEqual((it["origem"], it["id"], it["titulo"], it["disciplina_nome"]), ("tarefa", self.t_amanha, "T-amanha", "Cálculo"))
        nova = self.s.criar("Criada depois", prazo="2026-12-03")
        self.assertIn("Criada depois", self.titulos(self.cal.dia("2026-12-03")))
        self.s.editar(self.t_amanha, titulo="Renomeada", prioridade="alta", disciplina_id=self.d2)
        it = [i for i in self.cal.dia("2026-12-03") if i["id"] == self.t_amanha][0]
        self.assertEqual((it["titulo"], it["prioridade"], it["disciplina_nome"]), ("Renomeada", "alta", "Programação"))
        self.s.editar(self.t_amanha, prazo="2026-12-07")  # reposiciona
        self.assertNotIn(self.t_amanha, [i["id"] for i in self.cal.dia("2026-12-03")])
        self.assertIn(self.t_amanha, [i["id"] for i in self.cal.dia("2026-12-07")])
        self.s.concluir(self.t_amanha)  # continua visível, com o status atualizado
        it = [i for i in self.cal.dia("2026-12-07") if i["id"] == self.t_amanha][0]
        self.assertEqual((it["status"], it["concluido"]), ("concluida", True))
        self.s.reabrir(self.t_amanha)
        self.assertFalse([i for i in self.cal.dia("2026-12-07") if i["id"] == self.t_amanha][0]["concluido"])
        self.s.lixeira(self.t_amanha)
        self.assertNotIn(self.t_amanha, [i["id"] for i in self.cal.dia("2026-12-07")])
        self.s.excluir_definitivo(nova)
        self.assertNotIn("Criada depois", self.titulos(self.cal.dia("2026-12-03")))
        # nenhuma tarefa foi criada/duplicada pelo Calendário
        self.cal.mes(2026, 12)
        self.cal.proximos(None)
        self.assertEqual(self.ctx.conn.execute("SELECT COUNT(*) FROM tarefa").fetchone()[0], n)

    def test_tarefa_cancelada_ou_sem_prazo_nao_aparece(self):
        self.s.criar("sem prazo")
        self.s.criar("cancelada", prazo="2026-12-03", status="cancelada")
        todos = self.titulos(self.cal.itens_periodo("2026-12-01", "2026-12-31"))
        self.assertEqual(todos, ["T-hoje", "T-amanha", "T-fim-ano"])

    def test_sem_duplicatas_entre_tarefas_e_eventos(self):
        self.cal.criar_evento("Evento no mesmo dia", "2026-12-03")
        itens = self.cal.itens_periodo("2026-12-01", "2026-12-31")
        chaves = [(i["origem"], i["id"]) for i in itens]
        self.assertEqual(len(chaves), len(set(chaves)))
        self.assertEqual(len(itens), 4)

    # --- grade mensal e navegação ---
    def test_grade_do_mes(self):
        m = self.cal.mes(2026, 12)
        self.assertEqual((m["semanas"][0][0]["data"], m["semanas"][0][0]["no_mes"], len(m["semanas"])), ("2026-11-30", False, 5))
        self.assertEqual(m["semanas"][-1][-1]["data"], "2027-01-03")
        dias = [d for sem in m["semanas"] for d in sem]
        self.assertEqual([d["data"] for d in dias if d["hoje"]], ["2026-12-02"])  # data atual dinâmica
        self.assertEqual(sum(d["no_mes"] for d in dias), 31)
        d31 = [d for d in dias if d["data"] == "2026-12-31"][0]
        self.assertEqual((d31["total"], d31["tarefas"], d31["eventos"]), (1, 1, 0))
        self.rel.t = datetime(2027, 1, 15, 8)  # a "data de hoje" acompanha o relógio
        m2 = self.cal.mes(2027, 1)
        self.assertEqual([d["data"] for sem in m2["semanas"] for d in sem if d["hoje"]], ["2027-01-15"])
        self.assertIn("2026-12-31", [d["data"] for d in m2["semanas"][0]])  # dia do mês anterior aparece com seus itens
        self.assertEqual([d["total"] for d in m2["semanas"][0] if d["data"] == "2026-12-31"], [1])
        fev = self.cal.mes(2028, 2)
        self.assertEqual(sum(d["no_mes"] for sem in fev["semanas"] for d in sem), 29)  # bissexto

    def test_navegacao_entre_meses_e_anos(self):
        self.assertEqual(deslocar_mes(2026, 12, 1), (2027, 1))
        self.assertEqual(deslocar_mes(2027, 1, -1), (2026, 12))
        self.assertEqual(deslocar_mes(2026, 1, -1), (2025, 12))
        self.assertEqual(deslocar_mes(2026, 6, 24), (2028, 6))
        self.assertEqual(deslocar_mes(2026, 5, -17), (2024, 12))
        self.assertEqual(deslocar_mes(2026, 3, 12), (2027, 3))

    def test_eventos_passados_continuam_na_grade(self):
        self.cal.criar_evento("Passado", "2026-11-20")
        dias = [d for sem in self.cal.mes(2026, 11)["semanas"] for d in sem]
        self.assertEqual([d["total"] for d in dias if d["data"] == "2026-11-20"], [1])

    # --- datas importantes e carga ---
    def test_datas_importantes_e_feriado(self):
        self.cal.criar_evento("Prova", "2026-12-10", "prova")
        self.cal.criar_evento("Natal", "2026-12-25", "feriado")
        self.cal.criar_evento("Reunião", "2026-12-11", "reuniao")
        dias = {d["data"]: d for sem in self.cal.mes(2026, 12)["semanas"] for d in sem}
        self.assertEqual((dias["2026-12-10"]["importantes"], dias["2026-12-25"]["importantes"], dias["2026-12-11"]["importantes"]),
                         (["prova"], ["feriado"], []))

    def test_carga_usa_pendentes_reais(self):
        ids = [self.s.criar(f"c{i}", prazo="2026-12-05") for i in range(5)]
        dia = lambda: [d for sem in self.cal.mes(2026, 12)["semanas"] for d in sem if d["data"] == "2026-12-05"][0]
        self.assertEqual((dia()["total"], dia()["pendentes"], dia()["carga"]), (5, 5, "alta"))
        for i in ids[:3]:
            self.s.concluir(i)  # concluídas continuam no total, mas saem da carga
        self.assertEqual((dia()["total"], dia()["pendentes"], dia()["carga"]), (5, 2, "baixa"))
        self.cal.criar_evento("e1", "2026-12-05")
        self.cal.criar_evento("e2", "2026-12-05")
        self.cal.criar_evento("e3", "2026-12-05")  # eventos contam como compromissos
        self.assertEqual((dia()["pendentes"], dia()["carga"]), (5, "alta"))

    def test_dia_ordenado_e_vazio(self):
        self.cal.criar_evento("Reunião", "2026-12-04", "reuniao", hora_inicio="09:00")
        self.cal.criar_evento("Almoço", "2026-12-04", "pessoal")
        self.s.criar("T-cedo", prazo="2026-12-04", hora="08:00")
        self.s.criar("T-sem-hora", prazo="2026-12-04")
        self.assertEqual(self.titulos(self.cal.dia("2026-12-04")), ["T-cedo", "Reunião", "Almoço", "T-sem-hora"])
        self.assertEqual(self.cal.dia("2026-12-20"), [])

    # --- próximos eventos ---
    def test_proximos(self):
        c = self.cal
        c.criar_evento("E-passou-hoje", "2026-12-02", hora_inicio="08:00", hora_fim="09:00")
        c.criar_evento("E-hoje-tarde", "2026-12-02", hora_inicio="15:00")
        c.criar_evento("E-hoje-sem-hora", "2026-12-02")
        c.criar_evento("E-em-andamento", "2026-12-02", hora_inicio="09:30", hora_fim="11:00")
        c.criar_evento("E-ontem", "2026-12-01")
        c.criar_evento("E-12-dias", "2026-12-14", "prova")
        r = c.proximos(None)
        self.assertEqual(self.titulos(r["itens"]), ["E-em-andamento", "E-hoje-tarde", "E-hoje-sem-hora", "T-amanha", "E-12-dias", "T-fim-ano"])
        self.assertEqual([i["rotulo"] for i in r["itens"]], ["Hoje", "Hoje", "Hoje", "Amanhã", "Em 12 dias", "Em 29 dias"])
        lim = c.proximos(3)
        self.assertEqual((len(lim["itens"]), lim["total"]), (3, 6))
        self.s.concluir(self.t_amanha)  # concluída sai da lista
        self.assertNotIn("T-amanha", self.titulos(c.proximos(None)["itens"]))
        c.criar_evento("Novo amanhã", "2026-12-03")  # a lista acompanha as alterações
        self.assertIn("Novo amanhã", self.titulos(c.proximos(None)["itens"]))
        self.rel.t = datetime(2026, 12, 20, 8)  # virada do tempo: o passado sai
        self.assertEqual(self.titulos(c.proximos(None)["itens"]), ["T-fim-ano"])

    def test_filtros_combinados(self):
        self.cal.criar_evento("Prova C", "2026-12-10", "prova", disciplina_id=self.d1)
        self.cal.criar_evento("Prova P", "2026-12-11", "prova", disciplina_id=self.d2)
        self.cal.criar_evento("Pessoal", "2026-12-12", "pessoal")
        f = lambda **k: self.titulos(self.cal.itens_periodo("2026-12-01", "2026-12-31", **k))
        self.assertEqual(f(tipos={"prova"}), ["Prova C", "Prova P"])
        self.assertEqual(f(tipos={"tarefa"}), ["T-hoje", "T-amanha", "T-fim-ano"])
        self.assertEqual(f(disciplina_id=self.d2), ["Prova P", "T-fim-ano"])
        self.assertEqual(f(tipos={"tarefa", "prova"}, disciplina_id=self.d1), ["T-hoje", "T-amanha", "Prova C"])
        self.assertEqual(f(tipos={"pessoal"}, disciplina_id=self.d1), [])
        self.assertEqual(self.titulos(self.cal.proximos(None, tipos={"prova"}, disciplina_id=self.d1)["itens"]), ["Prova C"])
        dias = {d["data"]: d for sem in self.cal.mes(2026, 12, tipos={"prova"})["semanas"] for d in sem}
        self.assertEqual((dias["2026-12-10"]["total"], dias["2026-12-03"]["total"]), (1, 0))

    def test_marcas_da_grade_correspondem_aos_itens_reais(self):
        self.cal.criar_evento("Prova", "2026-12-10", "prova")
        t = self.s.criar("Entrega", prazo="2026-12-10")
        self.s.concluir(t)
        dia = [d for sem in self.cal.mes(2026, 12)["semanas"] for d in sem if d["data"] == "2026-12-10"][0]
        self.assertEqual(dia["total"], len(dia["marcas"]))
        self.assertEqual([(m["origem"], m["concluido"]) for m in dia["marcas"]], [("evento", False), ("tarefa", True)])
        self.assertEqual(dia["marcas"][0]["cor"], "#FF5F79")  # cor vem da categoria (dado estruturado)
        vazio = [d for sem in self.cal.mes(2026, 12)["semanas"] for d in sem if d["data"] == "2026-12-20"][0]
        self.assertEqual(vazio["marcas"], [])

    def test_alteracao_de_tarefa_emite_evento_para_o_calendario(self):
        vistos = []
        self.ctx.eventos.ouvir("tarefa_alterada", lambda ev, d: vistos.append(d["tipo"]))
        self.s.editar(self.t_hoje, prazo="2026-12-09")
        self.assertEqual(vistos, ["editada"])


class TestMigracao5(unittest.TestCase):
    def test_v4_para_v5_preserva_dados(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"
            c = sqlite3.connect(db)
            c.executescript("".join((MIGRACOES / f).read_text(encoding="utf-8") for f in
                                    ("001_inicial.sql", "002_hora_tarefa.sql", "003_status_desde.sql", "004_foco.sql"))
                            + "PRAGMA user_version=4;")
            c.execute("INSERT INTO tarefa(titulo, prazo) VALUES('Velha','2026-12-01')")
            c.commit()
            c.close()
            c = conectar(db)
            self.assertEqual(c.execute("SELECT titulo FROM tarefa").fetchone()[0], "Velha")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM categoria_evento").fetchone()[0], 8)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM evento").fetchone()[0], 0)
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
            c.close()
            self.assertTrue((Path(d) / "t.db.pre-v4.bak").exists())


if __name__ == "__main__":
    unittest.main()
