import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_foco import Relogio
from test_nucleo import Base
from organizador.db.conexao import MIGRACOES, conectar
from organizador.ui.tema import calendario_visual as V

H = "2026-12-02"


class TestTipoTarefa(Base):
    def setUp(self):
        super().setUp()
        self.rel = Relogio(datetime(2026, 12, 2, 10))
        self.cal, self.f = self.ctx.calendario, self.ctx.foco
        self.cal.agora = self.f.agora = self.rel
        self.d = self.ctx.disciplinas.criar(nome="ED")
        self.antiga = self.s.criar("Reposição de ED", prazo="2026-12-10", prioridade="alta", disciplina_id=self.d, descricao="x")

    def item(self, id, tipos=None, disc=None):
        return [i for i in self.cal.dia("2026-12-10", tipos, disc) if i["origem"] == "tarefa" and i["id"] == id]

    def test_padrao_e_criar_ja_como_avaliacao(self):
        self.assertEqual(self.s.r.obter(self.antiga)["tipo"], "tarefa")
        n = self.s.criar("Prova 1", prazo="2026-12-10", tipo="prova")
        self.assertEqual(self.item(n)[0]["tipo"], "prova")
        self.assertEqual(self.item(n)[0]["origem"], "tarefa")  # continua sendo tarefa do sistema

    def test_reclassificar_antiga_e_voltar_e_cadeia_de_tipos(self):
        for tipo in ("prova", "tarefa", "entrega", "prova", "reuniao", "tarefa"):
            self.s.alterar_tipo(self.antiga, tipo)
            it = self.item(self.antiga)[0]
            self.assertEqual((it["tipo"], self.s.r.obter(self.antiga)["tipo"]), (tipo, tipo))
        self.assertEqual(self.item(self.antiga)[0]["tipo_nome"], "Tarefa")

    def test_alterar_tipo_nao_mexe_em_mais_nada(self):
        antes = self.s.r.obter(self.antiga)
        self.s.alterar_tipo(self.antiga, "prova")
        depois = self.s.r.obter(self.antiga)
        for k in antes:
            if k not in ("tipo", "atualizado_em"):
                self.assertEqual(antes[k], depois[k], k)
        self.assertEqual(self.s.r.c.execute("SELECT COUNT(*) FROM tarefa").fetchone()[0], 1)
        self.assertEqual(self.s.r.c.execute("SELECT COUNT(*) FROM evento").fetchone()[0], 0)

    def test_cor_e_nome_acompanham_a_categoria_na_hora(self):
        self.assertEqual(V.estilo(self.item(self.antiga)[0]["tipo"])[0], "#22C55E")  # verde de Tarefa
        self.s.alterar_tipo(self.antiga, "prova")
        it = self.item(self.antiga)[0]
        self.assertEqual((it["tipo_nome"], V.estilo(it["tipo"], it["cor"])[0]), ("Provas e avaliações", "#3B9FF3"))  # azul
        cel = [d for s in self.cal.mes(2026, 12)["semanas"] for d in s if d["data"] == "2026-12-10"][0]
        self.assertEqual(cel["itens"][0]["tipo"], "prova")
        self.assertIn("prova", cel["importantes"])

    def test_filtros_consideram_o_tipo_atual_sem_duplicar(self):
        self.s.alterar_tipo(self.antiga, "prova")
        self.assertEqual(len(self.item(self.antiga, {"prova"})), 1)
        self.assertEqual(len(self.item(self.antiga, {"tarefa"})), 0)  # filtro "Tarefas" não a mostra mais
        self.assertEqual(len(self.item(self.antiga, {"entrega", "reuniao"})), 0)  # categoria desativada oculta
        self.assertEqual(len(self.item(self.antiga, None)), 1)
        self.assertEqual(len(self.cal.dia("2026-12-10", {"prova", "tarefa"})), 1)  # nunca duplicada
        self.assertEqual(len(self.item(self.antiga, {"prova"}, self.d)), 1)  # disciplina continua funcionando
        self.assertEqual(len(self.item(self.antiga, {"prova"}, self.d + 99)), 0)
        self.s.alterar_tipo(self.antiga, "tarefa")
        self.assertEqual(len(self.item(self.antiga, {"tarefa"})), 1)

    def test_continua_na_minha_semana_e_no_foco(self):
        self.s.alterar_tipo(self.antiga, "prova")
        ids = [t["id"] for dia in self.ctx.semana.semana(date(2026, 12, 10), H)["dias"] for t in dia["tarefas"]]
        self.assertEqual(ids, [self.antiga])
        self.f.selecionar(self.antiga)
        self.f.iniciar()
        self.rel.avanca(1500)
        self.f.tick()
        self.s.alterar_tipo(self.antiga, "entrega")  # reclassificar depois da sessão
        self.assertEqual(self.f.acumulado(self.antiga), {"sessoes": 1, "tempo_s": 1500, "parciais": 0})
        self.assertEqual(self.f.historico()[0]["tarefa_id"], self.antiga)
        self.assertEqual(self.f.tarefa_selecionada()["id"], self.antiga)

    def test_tipo_invalido_e_duplicar_preserva_tipo(self):
        with self.assertRaises(ValueError):
            self.s.alterar_tipo(self.antiga, "inexistente")
        with self.assertRaises(ValueError):
            self.s.criar("X", tipo="nada")
        with self.assertRaises(ValueError):
            self.s.alterar_tipo(9999, "prova")
        self.assertEqual(self.s.r.obter(self.antiga)["tipo"], "tarefa")
        self.s.alterar_tipo(self.antiga, "prova")
        c = self.s.duplicar(self.antiga)
        self.assertEqual(self.s.r.obter(c)["tipo"], "prova")

    def test_edicao_geral_pelo_formulario_inclui_tipo(self):
        self.s.editar(self.antiga, titulo="Reposição de ED (rev)", tipo="prova", prioridade="media")
        t = self.s.r.obter(self.antiga)
        self.assertEqual((t["titulo"], t["tipo"], t["prioridade"]), ("Reposição de ED (rev)", "prova", "media"))

    def test_evento_de_tarefa_alterada_e_persistencia_ao_reabrir(self):
        vistos = []
        self.ctx.eventos.ouvir("tarefa_alterada", lambda ev, d: vistos.append(d["tipo"]))
        self.s.alterar_tipo(self.antiga, "prova")
        self.assertEqual(vistos, ["editada"])  # o calendário/semana são avisados e recarregam sozinhos
        self.ctx.fechar()
        self.ctx.abrir()
        self.assertEqual(self.ctx.tarefas.r.obter(self.antiga)["tipo"], "prova")
        self.assertEqual(self.ctx.calendario.dia("2026-12-10")[0]["tipo"], "prova")


class TestMigracao6(unittest.TestCase):
    def test_tarefas_antigas_ficam_como_tarefa_sem_classificacao_automatica(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"
            c = sqlite3.connect(db)
            c.executescript("".join((MIGRACOES / f).read_text(encoding="utf-8") for f in
                                    ("001_inicial.sql", "002_hora_tarefa.sql", "003_status_desde.sql", "004_foco.sql",
                                     "005_calendario.sql")) + "PRAGMA user_version=5;")
            c.execute("INSERT INTO tarefa(titulo, prazo) VALUES('Prova de Cálculo','2026-12-01')")
            c.execute("INSERT INTO tarefa(titulo, prazo) VALUES('Estudar','2026-12-02')")
            c.commit()
            c.close()
            c = conectar(db)
            self.assertEqual([r[0] for r in c.execute("SELECT tipo FROM tarefa ORDER BY id")], ["tarefa", "tarefa"])
            self.assertEqual(c.execute("SELECT titulo FROM tarefa ORDER BY id").fetchall()[0][0], "Prova de Cálculo")
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 8)
            c.close()
            self.assertTrue((Path(d) / "t.db.pre-v5.bak").exists())


if __name__ == "__main__":
    unittest.main()
