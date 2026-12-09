"""Estudos em Grupo, fase 3: salas, convites, membros, papéis, permissões e histórico (sem Qt, servidor falso).
As regras de acesso de verdade são testadas no servidor (servidor/supabase/tests/0002_salas_test.sql)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from organizador.contexto import Contexto
from organizador.grupo.backend.base import CONVITE_INVALIDO, ErroDados, Permissoes
from organizador.grupo.backend.falso import BackendFalso
from organizador.grupo.cofre import CofreMemoria
from organizador.grupo.conta import ServicoConta
from organizador.grupo.salas import ICONES_SALA, ServicoSalas, descrever, normalizar_codigo
from organizador.ui.tema.icones import ICONE_CADASTRO

URL, PUB = "https://abcdefgh.supabase.co", "sb_publishable_AbCdEf0123456789xyz"


class Relogio:
    t = 1_800_000_000.0

    def __call__(self):
        return self.t


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.relogio = Relogio()
        self.backend = BackendFalso(exige_confirmacao=False, relogio=self.relogio)
        self.ctxs, self.pessoas = [], {}
        for nome in ("Ana", "Bruno", "Carla"):
            self.pessoas[nome] = self._pessoa(nome)

    def _pessoa(self, nome):
        ctx = Contexto(Path(self.tmp.name) / f"{nome}.db")  # cada pessoa no próprio computador
        self.ctxs.append(ctx)
        ctx.grupo_config.definir_ligado(True)
        ctx.grupo_config.definir_servidor(URL, PUB)
        conta = ServicoConta(ctx.grupo_config, lambda u, k: self.backend, lambda u: CofreMemoria(), self.relogio)
        conta.cadastrar(nome, f"{nome.lower()}@exemplo.com", "senha1234", "senha1234")
        return ServicoSalas(conta)

    def tearDown(self):
        for c in self.ctxs:
            c.fechar()
        self.tmp.cleanup()

    @property
    def ana(self):
        return self.pessoas["Ana"]

    @property
    def bruno(self):
        return self.pessoas["Bruno"]

    @property
    def carla(self):
        return self.pessoas["Carla"]

    def sala_com_bruno(self):
        sid = self.ana.criar("Turma de Computação", "Revisão para a P2", "computador", "#A879FF")
        codigo = self.ana.gerar_convite(sid, 7, 10)
        self.bruno.entrar(codigo.lower().replace("-", " "))
        return sid


class TestValidacoes(unittest.TestCase):
    def test_codigo(self):
        self.assertEqual(normalizar_codigo(" abcde fghjk "), "ABCDE-FGHJK")
        self.assertEqual(normalizar_codigo("ABCDE-FGHJK"), "ABCDE-FGHJK")
        for ruim in ("", "ABCDE", "ABCDE-FGHJ0", "ABCDE-FGHJI", "ABCDE-FGHJKL"):
            with self.assertRaises(ErroDados):
                normalizar_codigo(ruim)

    def test_icones_sao_os_das_disciplinas(self):
        self.assertEqual(set(ICONES_SALA), set(ICONE_CADASTRO))


class TestSalas(Base):
    def test_criar_e_listar(self):
        sid = self.ana.criar("  Turma   de Computação ", " Revisão ", "computador", "#A879FF")
        [s] = self.ana.minhas_salas()
        self.assertEqual((s.id, s.nome, s.descricao, s.papel, s.membros), (sid, "Turma de Computação", "Revisão",
                                                                         "dono", 1))
        self.assertTrue(s.administra)
        self.assertEqual(self.bruno.minhas_salas(), [])

    def test_validacao_local_nao_chama_servidor(self):
        antes = len(self.backend.chamadas)
        for args in (("", "", "livro", "#22BDF2"), ("x" * 61, "", "livro", "#22BDF2"),
                     ("Ok", "y" * 201, "livro", "#22BDF2"), ("Ok", "", "nao-existe", "#22BDF2"),
                     ("Ok", "", "livro", "azul")):
            with self.assertRaises(ErroDados):
                self.ana.criar(*args)
        with self.assertRaises(ErroDados):
            self.ana.entrar("curto")
        with self.assertRaises(ErroDados):
            self.ana.gerar_convite("s1", 2, 10)  # validade fora da lista
        self.assertEqual(len(self.backend.chamadas), antes)

    def test_convite_e_entrada(self):
        sid = self.sala_com_bruno()
        [s] = self.bruno.minhas_salas()
        self.assertEqual((s.id, s.papel, s.membros), (sid, "membro", 2))
        nomes = [(m.nome, m.papel, m.sou_eu) for m in self.bruno.membros(sid)]
        self.assertEqual(nomes, [("Ana", "dono", False), ("Bruno", "membro", True)])
        [c] = self.ana.convites(sid)
        self.assertEqual(c.usos, 1)
        self.assertEqual(self.bruno.convites(sid), [])  # membro comum não vê convites

    def test_convite_revogado_e_esgotado(self):
        sid = self.ana.criar("Cálculo II", "", "calculadora", "#F59E0B")
        um = self.ana.gerar_convite(sid, 1, 1)
        self.bruno.entrar(um)
        with self.assertRaises(ErroDados) as e:
            self.carla.entrar(um)
        self.assertEqual(str(e.exception), CONVITE_INVALIDO)
        outro = self.ana.gerar_convite(sid, 7, 5)
        cid = next(c.id for c in self.ana.convites(sid) if c.usos == 0)
        self.ana.revogar_convite(cid)
        with self.assertRaises(ErroDados):
            self.carla.entrar(outro)
        self.relogio.t += 2 * 86400  # o primeiro convite (1 dia) venceu
        from datetime import datetime, timezone
        agora = datetime.fromtimestamp(self.relogio.t, timezone.utc)
        self.assertEqual(sorted(c.situacao(agora) for c in self.ana.convites(sid)), ["revogado", "vencido"])

    def test_estranho_nao_ve_nem_mexe(self):
        sid = self.sala_com_bruno()
        for acao in (lambda: self.carla.membros(sid), lambda: self.carla.historico(sid),
                     lambda: self.carla.gerar_convite(sid), lambda: self.carla.excluir(sid),
                     lambda: self.carla.permissoes(sid)):
            with self.assertRaises(ErroDados):
                acao()

    def test_papeis(self):
        sid = self.sala_com_bruno()
        codigo = self.ana.gerar_convite(sid)
        self.carla.entrar(codigo)
        uid = {m.nome: m.usuario_id for m in self.ana.membros(sid)}
        with self.assertRaises(ErroDados):  # membro comum não remove ninguém
            self.bruno.remover(sid, uid["Carla"])
        self.ana.definir_papel(sid, uid["Bruno"], "moderador")
        with self.assertRaises(ErroDados):  # moderador não remove o dono
            self.bruno.remover(sid, uid["Ana"])
        self.bruno.remover(sid, uid["Carla"])
        self.assertEqual(self.carla.minhas_salas(), [])
        with self.assertRaises(ErroDados):  # dono não sai sem transferir
            self.ana.sair(sid)
        self.ana.transferir(sid, uid["Bruno"])
        self.ana.sair(sid)
        [s] = self.bruno.minhas_salas()
        self.assertEqual((s.papel, s.membros), ("dono", 1))

    def test_permissoes_comecam_desligadas_e_sao_por_sala(self):
        sid = self.sala_com_bruno()
        outra = self.ana.criar("Estrutura de Dados", "", "codigo", "#22C55E")
        self.assertEqual(self.bruno.permissoes(sid), Permissoes())
        salvo = self.bruno.salvar_permissoes(sid, Permissoes(tempo_total=True, ranking=True))
        self.assertTrue(salvo.tempo_total and salvo.ranking and not salvo.tempo_disciplina)
        self.assertEqual(self.ana.permissoes(sid), Permissoes())  # a do dono não mudou
        self.assertEqual(self.ana.permissoes(outra), Permissoes())
        with self.assertRaises(ErroDados):
            self.bruno.permissoes(outra)  # não é membro da outra sala

    def test_arquivar_bloqueia_convites(self):
        sid = self.sala_com_bruno()
        self.ana.arquivar(sid)
        self.assertTrue(self.ana.minhas_salas()[0].arquivada)
        with self.assertRaises(ErroDados):
            self.ana.gerar_convite(sid)
        self.assertTrue(all(c.revogado_em for c in self.ana.convites(sid)))
        self.ana.arquivar(sid, False)
        self.ana.gerar_convite(sid)

    def test_excluir_sala_e_conta(self):
        sid = self.sala_com_bruno()
        self.ana.excluir(sid)
        self.assertEqual(self.bruno.minhas_salas(), [])
        sid = self.sala_com_bruno()
        self.ana.conta.excluir_conta()  # a sala criada por Ana vai junto
        self.assertEqual(self.bruno.minhas_salas(), [])

    def test_limite_de_10_salas(self):
        for i in range(10):
            self.carla.criar(f"Sala {i}", "", "livro", "#22BDF2")
        with self.assertRaises(ErroDados):
            self.carla.criar("Sala 11", "", "livro", "#22BDF2")

    def test_historico_legivel(self):
        sid = self.sala_com_bruno()
        frases = [descrever(a) for a in self.ana.historico(sid)]
        self.assertEqual(frases[0], "Bruno entrou na sala")
        self.assertIn("Ana criou um convite", frases)
        self.assertIn("Ana criou a sala", frases)

    def test_denuncia(self):
        sid = self.sala_com_bruno()
        ana_id = next(m.usuario_id for m in self.bruno.membros(sid) if m.nome == "Ana")
        with self.assertRaises(ErroDados):
            self.bruno.denunciar(sid, ana_id, "oi")
        self.bruno.denunciar(sid, ana_id, "Comentários ofensivos")
        self.assertEqual(len(self.backend.denuncias_), 1)
        self.assertEqual(len(self.ana.detalhes(sid)["denuncias"]), 1)
        self.assertEqual(self.bruno.detalhes(sid)["denuncias"], [])

    def test_detalhes_em_uma_ida(self):
        sid = self.sala_com_bruno()
        d = self.bruno.detalhes(sid)
        self.assertEqual((d["sala"].id, len(d["membros"]), d["permissoes"], d["convites"]), (sid, 2, Permissoes(), []))
        self.assertTrue(d["historico"])
        self.assertEqual(len(self.ana.detalhes(sid)["convites"]), 1)  # quem administra recebe os convites
        with self.assertRaises(ErroDados):
            self.carla.detalhes(sid)


if __name__ == "__main__":
    unittest.main()
