"""Estudos em Grupo, fase 2: configuração, conta e isolamento do resto do app (sem Qt e sem rede)."""
import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
from organizador.contexto import Contexto
from organizador.grupo.backend.base import (ErroCredenciais, ErroDados, ErroEmailNaoConfirmado, ErroRede,
                                            ErroSessaoExpirada)
from organizador.grupo.backend.falso import BackendFalso
from organizador.grupo.cofre import CofreMemoria
from organizador.grupo.config import ConfigInvalida, validar_chave_publica, validar_url
from organizador.grupo.conta import ServicoConta

URL = "https://abcdefgh.supabase.co"
PUB = "sb_publishable_AbCdEf0123456789xyz"


def _jwt(role):
    corpo = base64.urlsafe_b64encode(json.dumps({"role": role}).encode()).decode().rstrip("=")
    return f"eyJhbGciOiJIUzI1NiJ9.{corpo}.assinatura"


class Relogio:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ctx = Contexto(Path(self.tmp.name) / "t.db")
        self.cfg = self.ctx.grupo_config
        self.relogio = Relogio()
        self.backend = BackendFalso(relogio=self.relogio)
        self.cofre = CofreMemoria()
        self.conta = ServicoConta(self.cfg, lambda url, chave: self.backend, lambda url: self.cofre, self.relogio)

    def tearDown(self):
        self.ctx.fechar()
        self.tmp.cleanup()

    def ligar(self):
        self.cfg.definir_ligado(True)
        self.cfg.definir_servidor(URL, PUB)


class TestValidacao(unittest.TestCase):
    def test_chave_publica_aceita(self):
        self.assertEqual(validar_chave_publica(f"  {PUB} "), PUB)
        self.assertTrue(validar_chave_publica(_jwt("anon")))

    def test_chave_secreta_recusada(self):
        for chave in ("sb_secret_AbCdEf0123456789xyz", _jwt("service_role")):
            with self.assertRaises(ConfigInvalida) as e:
                validar_chave_publica(chave)
            self.assertIn("chave", str(e.exception).lower())

    def test_chave_desconhecida_ou_vazia(self):
        for chave in ("", "abc", "sb_publishable_", _jwt("authenticated")):
            with self.assertRaises(ConfigInvalida):
                validar_chave_publica(chave)

    def test_url(self):
        self.assertEqual(validar_url(URL + "/"), URL)
        self.assertEqual(validar_url("http://127.0.0.1:54321"), "http://127.0.0.1:54321")
        for ruim in ("", "http://abc.supabase.co", "https://abc.supabase.co/rest/v1", "ftp://x", "abc.supabase.co"):
            with self.assertRaises(ConfigInvalida):
                validar_url(ruim)


class TestConfig(Base):
    def test_padrao_desligado_e_sem_servidor(self):
        self.assertFalse(self.cfg.ligado())
        self.assertIsNone(self.cfg.servidor())
        self.assertEqual(self.conta.estado(), "desligado")

    def test_ligar_e_configurar(self):
        self.cfg.definir_ligado(True)
        self.assertEqual(self.conta.estado(), "sem_servidor")
        self.cfg.definir_servidor(URL, PUB)
        self.assertEqual(self.cfg.servidor(), (URL, PUB))
        self.assertEqual(self.conta.estado(), "desconectado")

    def test_servidor_invalido_nao_grava(self):
        with self.assertRaises(ConfigInvalida):
            self.cfg.definir_servidor(URL, "sb_secret_AbCdEf0123456789xyz")
        self.assertIsNone(self.cfg.servidor())

    def test_dispositivo_estavel(self):
        d = self.cfg.dispositivo_id()
        self.assertEqual(d, self.cfg.dispositivo_id())
        self.assertEqual(len(d), 36)

    def test_nada_secreto_no_banco(self):
        self.ligar()
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "lucas@exemplo.com", "senha1234", "senha1234")
        valores = " ".join(r["valor"] or "" for r in self.ctx.conn.execute("SELECT valor FROM configuracao"))
        self.assertNotIn("senha1234", valores)
        self.assertNotIn("rt-", valores)
        self.assertNotIn("at-", valores)


class TestConta(Base):
    def setUp(self):
        super().setUp()
        self.ligar()

    def test_cadastro_com_confirmacao(self):
        self.assertFalse(self.conta.cadastrar("Lucas", "Lucas@Exemplo.com ", "senha1234", "senha1234"))
        self.assertEqual(self.conta.estado(), "desconectado")
        self.assertEqual(self.conta.ultimo_email, "lucas@exemplo.com")
        with self.assertRaises(ErroEmailNaoConfirmado):
            self.conta.entrar("lucas@exemplo.com", "senha1234")
        self.backend.confirmar("lucas@exemplo.com")
        self.conta.entrar("lucas@exemplo.com", "senha1234")
        self.assertEqual(self.conta.estado(), "conectado")
        self.assertEqual(self.cofre.ler(), self.conta.sessao.refresh_token)

    def test_validacoes_locais_nao_chamam_o_servidor(self):
        casos = [("", "a@b.com", "senha1234", "senha1234"), ("Lucas", "nao-e-email", "senha1234", "senha1234"),
                 ("Lucas", "a@b.com", "curta1", "curta1"), ("Lucas", "a@b.com", "somenteletras", "somenteletras"),
                 ("Lucas", "a@b.com", "senha1234", "senha9999"), ("x" * 41, "a@b.com", "senha1234", "senha1234")]
        for c in casos:
            with self.assertRaises(ErroDados):
                self.conta.cadastrar(*c)
        self.assertEqual(self.backend.chamadas, [])

    def test_senha_errada(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        self.conta.sair()
        with self.assertRaises(ErroCredenciais):
            self.conta.entrar("a@b.com", "outra1234")
        self.assertEqual(self.conta.estado(), "desconectado")

    def test_restaurar_login_salvo(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        # outro processo do app (ex.: reabrir o programa) com o mesmo cofre
        nova = ServicoConta(self.cfg, lambda u, k: self.backend, lambda u: self.cofre, self.relogio)
        self.assertTrue(nova.tem_login_salvo())
        s = nova.restaurar()
        self.assertEqual(s.email, "a@b.com")
        self.assertEqual(nova.estado(), "conectado")

    def test_restaurar_token_invalido_apaga(self):
        self.cofre.gravar("rt-que-nao-existe")
        self.assertIsNone(self.conta.restaurar())
        self.assertIsNone(self.cofre.ler())

    def test_restaurar_offline_mantem_token(self):
        self.cofre.gravar("rt-1")
        self.backend.offline = True
        with self.assertRaises(ErroRede):
            self.conta.restaurar()
        self.assertEqual(self.cofre.ler(), "rt-1")

    def test_renova_perto_de_expirar(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        antigo = self.conta.sessao.access_token
        self.relogio.t += 3600 - 30  # faltam 30 s
        self.assertEqual(self.conta.perfil().nome_exibicao, "Lucas")
        self.assertNotEqual(self.conta.sessao.access_token, antigo)
        self.assertEqual(self.cofre.ler(), self.conta.sessao.refresh_token)

    def test_renovacao_recusada_desconecta(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        self.backend.refresh.clear()  # ex.: sessão revogada no servidor
        self.relogio.t += 4000
        with self.assertRaises(ErroSessaoExpirada):
            self.conta.perfil()
        self.assertEqual(self.conta.estado(), "desconectado")
        self.assertIsNone(self.cofre.ler())

    def test_atualizar_nome(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        self.assertEqual(self.conta.atualizar_nome("  Lucas   S. ").nome_exibicao, "Lucas S.")

    def test_sair_offline_ainda_sai(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        self.backend.offline = True
        self.conta.sair()
        self.assertEqual(self.conta.estado(), "desconectado")
        self.assertIsNone(self.cofre.ler())

    def test_excluir_conta_nao_toca_dados_locais(self):
        self.backend.exige_confirmacao = False
        tid = self.ctx.tarefas.criar("Lista 3")
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        self.conta.excluir_conta()
        self.assertNotIn("a@b.com", self.backend.usuarios)
        self.assertEqual(self.conta.estado(), "desconectado")
        self.assertIsNone(self.conta.ultimo_email)
        self.assertIsNotNone(self.ctx.tarefas.r.obter(tid))

    def test_desligar(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        self.cfg.definir_ligado(False)
        self.conta.sair()
        self.assertEqual(self.conta.estado(), "desligado")
        self.assertIsNone(self.cofre.ler())
        self.assertIn("a@b.com", self.backend.usuarios)  # a conta continua no servidor

    def test_trocar_servidor_descarta_sessao(self):
        self.backend.exige_confirmacao = False
        self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
        self.cfg.definir_servidor("https://outro1234.supabase.co", PUB)
        self.assertEqual(self.conta.estado(), "desconectado")


class TestThreads(Base):
    def test_conta_funciona_fora_da_thread_da_conexao(self):
        """As telas chamam a conta numa thread separada; o SQLite só aceita a thread que criou a conexão."""
        import threading
        self.ligar()
        self.backend.exige_confirmacao = False
        erros = []

        def trabalho():
            try:
                self.conta.cadastrar("Lucas", "a@b.com", "senha1234", "senha1234")
                self.conta.perfil()
                self.conta.sair()
                self.conta.entrar("a@b.com", "senha1234")
                self.conta.restaurar()
                self.conta.excluir_conta()
            except Exception as e:  # noqa: BLE001
                erros.append(e)

        t = threading.Thread(target=trabalho)
        t.start()
        t.join(10)
        self.assertEqual(erros, [])

    def test_leitura_da_config_reflete_gravacao(self):
        self.ligar()
        outra = type(self.cfg)(self.ctx.conn)  # nova cópia em memória lê o que foi gravado no banco
        self.assertEqual(outra.servidor(), (URL, PUB))
        self.assertTrue(outra.ligado())


class TestIsolamento(unittest.TestCase):
    def test_app_sem_modulo_nao_carrega_rede(self):
        """Com o módulo desligado, abrir o contexto não importa httpx nem keyring."""
        codigo = ("import sys, tempfile, pathlib; sys.path.insert(0, r'%s');"
                  "from organizador.contexto import Contexto;"
                  "d = tempfile.mkdtemp(); c = Contexto(pathlib.Path(d) / 't.db'); c.fechar();"
                  "print('httpx' in sys.modules, 'keyring' in sys.modules)") % (RAIZ / "src")
        saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, check=True).stdout
        self.assertEqual(saida.strip(), "False False")


if __name__ == "__main__":
    unittest.main()
