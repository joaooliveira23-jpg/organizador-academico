"""Cliente HTTPS do Supabase (grupo/backend/supabase.py) contra respostas simuladas: cabeçalhos, rotas e erros."""
import json
import sys
import unittest
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from organizador.grupo.backend.base import (CONVITE_INVALIDO, ErroCredenciais, ErroDados, ErroEmailNaoConfirmado,
                                            ErroJaCadastrado, ErroLimite, ErroPermissao, ErroRede, ErroSenhaFraca,
                                            ErroServidor, ErroSessaoExpirada, Permissoes, Sessao)
from organizador.grupo.backend.supabase import BackendSupabase

URL = "https://abcdefgh.supabase.co"
PUB = "sb_publishable_AbCdEf0123456789xyz"
TOKEN = {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "token_type": "bearer",
         "user": {"id": "u-1", "email": "a@b.com"}}


class Servidor:
    """Transporte simulado: guarda as requisições e responde com a função `responder`."""

    def __init__(self, responder):
        self.pedidos, self.responder = [], responder

    def __call__(self, req):
        self.pedidos.append(req)
        return self.responder(req)


def backend(responder):
    srv = Servidor(responder)
    return BackendSupabase(URL, PUB, httpx.Client(transport=httpx.MockTransport(srv)), relogio=lambda: 1000.0), srv


def erro(status, **corpo):
    return lambda req: httpx.Response(status, json=corpo)


class TestRotas(unittest.TestCase):
    def test_entrar(self):
        b, srv = backend(lambda r: httpx.Response(200, json=TOKEN))
        s = b.entrar("a@b.com", "senha1234")
        self.assertEqual((s.access_token, s.refresh_token, s.usuario_id, s.expira_em), ("AT", "RT", "u-1", 4600.0))
        r = srv.pedidos[0]
        self.assertEqual(r.url.path, "/auth/v1/token")
        self.assertEqual(r.url.params["grant_type"], "password")
        self.assertEqual(r.headers["apikey"], PUB)
        self.assertNotIn("authorization", r.headers)  # a chave pública nunca vai como Bearer
        self.assertEqual(json.loads(r.content), {"email": "a@b.com", "password": "senha1234"})

    def test_expires_at_tem_prioridade(self):
        b, _ = backend(lambda r: httpx.Response(200, json={**TOKEN, "expires_at": 9999}))
        self.assertEqual(b.entrar("a@b.com", "x").expira_em, 9999.0)

    def test_cadastro_pendente_e_com_sessao(self):
        b, srv = backend(lambda r: httpx.Response(200, json={"id": "u-1", "email": "a@b.com",
                                                              "confirmation_sent_at": "2026-12-09T00:00:00Z"}))
        self.assertTrue(b.cadastrar("a@b.com", "senha1234", "Lucas").precisa_confirmar)
        corpo = json.loads(srv.pedidos[0].content)
        self.assertEqual(corpo["data"], {"nome_exibicao": "Lucas"})
        b, _ = backend(lambda r: httpx.Response(200, json=TOKEN))
        self.assertFalse(b.cadastrar("a@b.com", "senha1234", "Lucas").precisa_confirmar)

    def test_renovar_e_sair(self):
        b, srv = backend(lambda r: httpx.Response(200, json=TOKEN) if r.url.path.endswith("token")
                         else httpx.Response(204))
        s = b.renovar("RT0")
        self.assertEqual(srv.pedidos[0].url.params["grant_type"], "refresh_token")
        b.sair(s)
        self.assertEqual(srv.pedidos[1].url.path, "/auth/v1/logout")
        self.assertEqual(srv.pedidos[1].headers["authorization"], "Bearer AT")

    def test_perfil_usa_token_do_usuario_e_filtra_pelo_id(self):
        b, srv = backend(lambda r: httpx.Response(200, json=[{"id": "u-1", "nome_exibicao": "Lucas"}]))
        s = Sessao("AT", "RT", 9e9, "u-1", "a@b.com")
        self.assertEqual(b.perfil(s).nome_exibicao, "Lucas")
        r = srv.pedidos[0]
        self.assertEqual((r.url.path, r.url.params["id"]), ("/rest/v1/perfil", "eq.u-1"))
        self.assertEqual((r.headers["authorization"], r.headers["apikey"]), ("Bearer AT", PUB))

    def test_atualizar_nome_e_excluir(self):
        b, srv = backend(lambda r: httpx.Response(200, json=[{"id": "u-1", "nome_exibicao": "Novo"}])
                         if r.method == "PATCH" else httpx.Response(204))
        s = Sessao("AT", "RT", 9e9, "u-1", "a@b.com")
        self.assertEqual(b.atualizar_nome(s, "Novo").nome_exibicao, "Novo")
        self.assertEqual(srv.pedidos[0].headers["prefer"], "return=representation")
        b.excluir_conta(s)
        self.assertEqual(srv.pedidos[1].url.path, "/rest/v1/rpc/excluir_minha_conta")


class TestErros(unittest.TestCase):
    def checa(self, responder, tipo, chamada=lambda b: b.entrar("a@b.com", "senha1234")):
        b, _ = backend(responder)
        with self.assertRaises(tipo) as e:
            chamada(b)
        self.assertNotIn("senha1234", str(e.exception) + str(e.exception.detalhe))
        return e.exception

    def test_mapeamento(self):
        self.checa(erro(400, code=400, error_code="invalid_credentials", msg="Invalid login credentials"),
                   ErroCredenciais)
        self.checa(erro(400, error="invalid_grant", error_description="Invalid login credentials"), ErroCredenciais)
        self.checa(erro(400, error_code="email_not_confirmed", msg="Email not confirmed"), ErroEmailNaoConfirmado)
        self.checa(erro(422, error_code="user_already_exists", msg="User already registered"), ErroJaCadastrado)
        self.checa(erro(422, error_code="weak_password", msg="Password should be at least 6 characters"),
                   ErroSenhaFraca)
        self.checa(erro(429, error_code="over_email_send_rate_limit"), ErroLimite)
        self.checa(erro(503, message="upstream"), ErroServidor)
        self.checa(lambda r: httpx.Response(500, text="<html>"), ErroServidor)

    def test_renovacao_recusada_vira_sessao_expirada(self):
        self.checa(erro(400, error_code="refresh_token_already_used"), ErroSessaoExpirada, lambda b: b.renovar("x"))
        self.checa(erro(400, error="invalid_grant", error_description="Invalid Refresh Token"), ErroSessaoExpirada,
                   lambda b: b.renovar("x"))

    def test_jwt_expirado_no_banco(self):
        s = Sessao("AT", "RT", 9e9, "u-1", "a@b.com")
        self.checa(erro(401, code="PGRST301", message="JWT expired"), ErroSessaoExpirada, lambda b: b.perfil(s))

    def test_perfil_vazio(self):
        s = Sessao("AT", "RT", 9e9, "u-1", "a@b.com")
        self.checa(lambda r: httpx.Response(200, json=[]), ErroDados, lambda b: b.perfil(s))

    def test_sem_rede(self):
        def cai(req):
            raise httpx.ConnectError("falhou", request=req)
        self.checa(cai, ErroRede)

        def demora(req):
            raise httpx.ReadTimeout("lento", request=req)
        self.checa(demora, ErroRede)


SESSAO = Sessao("AT", "RT", 9e9, "u-1", "a@b.com")


class TestSalas(unittest.TestCase):
    def test_rpc_minhas_salas(self):
        linha = {"id": "s-1", "nome": "Turma", "descricao": "", "icone": "livro", "cor": "#22BDF2", "papel": "dono",
                 "membros": 3, "criada_em": "2026-12-09T03:00:00+00:00", "arquivada_em": None}
        b, srv = backend(lambda r: httpx.Response(200, json=[linha]))
        [s] = b.minhas_salas(SESSAO)
        self.assertEqual((s.id, s.papel, s.membros, s.arquivada), ("s-1", "dono", 3, False))
        self.assertEqual(s.criada_em.year, 2026)
        r = srv.pedidos[0]
        self.assertEqual((r.method, r.url.path), ("POST", "/rest/v1/rpc/minhas_salas"))
        self.assertEqual(r.headers["authorization"], "Bearer AT")

    def test_rpc_com_argumentos(self):
        b, srv = backend(lambda r: httpx.Response(200, json="ABCDE-FGHJK"))
        self.assertEqual(b.gerar_convite(SESSAO, "s-1", 7, 10), "ABCDE-FGHJK")
        self.assertEqual(json.loads(srv.pedidos[0].content), {"sala": "s-1", "validade_dias": 7, "usos_max": 10})

    def test_funcao_sem_retorno(self):
        b, _ = backend(lambda r: httpx.Response(204))
        self.assertIsNone(b.sair_da_sala(SESSAO, "s-1"))
        b, _ = backend(lambda r: httpx.Response(200, content=b""))
        self.assertIsNone(b.excluir_sala(SESSAO, "s-1"))

    def test_convite_invalido_vem_vazio(self):
        b, _ = backend(lambda r: httpx.Response(200, json=None))
        with self.assertRaises(ErroDados) as e:
            b.entrar_por_convite(SESSAO, "ABCDE-FGHJK")
        self.assertEqual(str(e.exception), CONVITE_INVALIDO)

    def test_mensagem_do_servidor_chega_igual(self):
        msg = "Você é o dono. Transfira a sala para outro membro antes de sair, ou exclua a sala."
        b, _ = backend(erro(400, code="P0001", message=msg, details=None, hint=None))
        with self.assertRaises(ErroDados) as e:
            b.sair_da_sala(SESSAO, "s-1")
        self.assertEqual(str(e.exception), msg)

    def test_sem_permissao(self):
        b, _ = backend(erro(403, code="42501", message="permission denied for table convite"))
        with self.assertRaises(ErroPermissao):
            b.convites(SESSAO, "s-1")

    def test_permissoes_so_da_propria_linha(self):
        b, srv = backend(lambda r: httpx.Response(200, json=[{"sala_id": "s-1", "usuario_id": "u-1",
                                                               "tempo_total": True, "ranking": False}]))
        p = b.salvar_permissoes(SESSAO, "s-1", Permissoes(tempo_total=True))
        self.assertTrue(p.tempo_total)
        r = srv.pedidos[0]
        self.assertEqual((r.method, r.url.params["sala_id"], r.url.params["usuario_id"]), ("PATCH", "eq.s-1", "eq.u-1"))
        self.assertEqual(json.loads(r.content)["tarefas_qtd"], False)

    def test_convites_nao_pedem_o_hash(self):
        b, srv = backend(lambda r: httpx.Response(200, json=[]))
        b.convites(SESSAO, "s-1")
        self.assertNotIn("codigo", srv.pedidos[0].url.params["select"])


if __name__ == "__main__":
    unittest.main()
