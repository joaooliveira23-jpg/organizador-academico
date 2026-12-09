"""Implementação do contrato `BackendGrupo` sobre o Supabase, só com HTTPS (httpx).

- Auth (`/auth/v1/...`): cadastro, login por e-mail e senha, renovação do token, logout, reenvio de confirmação e
  recuperação de senha.
- Banco (`/rest/v1/...`): tabela `perfil` e a função `excluir_minha_conta`, protegidas por RLS no servidor
  (servidor/supabase/migrations/0001_perfil.sql).
A chave pública vai no cabeçalho `apikey`; o token do usuário, em `Authorization: Bearer`. Senhas e tokens nunca
entram nas mensagens de erro."""
import time

import httpx

from organizador.grupo.backend.base import (ErroCredenciais, ErroDados, ErroEmailNaoConfirmado, ErroGrupo,
                                            ErroJaCadastrado, ErroLimite, ErroRede, ErroSenhaFraca,
                                            ErroServidor, ErroSessaoExpirada, Perfil, ResultadoCadastro, Sessao)

TEMPO_LIMITE = 15.0
NOME_MAX = 40


def _json(resp):
    try:
        d = resp.json()
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def _erro(resp, renovando=False):
    """Converte uma resposta de erro do Supabase em um ErroGrupo com mensagem amigável."""
    d = _json(resp)
    codigo = str(d.get("error_code") or d.get("code") or d.get("error") or "").lower()
    texto = str(d.get("msg") or d.get("message") or d.get("error_description") or "").lower()
    detalhe = f"HTTP {resp.status_code} {codigo} {texto}".strip()
    s = resp.status_code
    if s == 429 or "rate_limit" in codigo or "over_email_send_rate_limit" in codigo:
        return ErroLimite(detalhe=detalhe)
    if s >= 500:
        return ErroServidor(detalhe=detalhe)
    if renovando or "refresh_token" in codigo:
        return ErroSessaoExpirada(detalhe=detalhe)
    if "email_not_confirmed" in codigo or "email not confirmed" in texto:
        return ErroEmailNaoConfirmado(detalhe=detalhe)
    if "invalid_credentials" in codigo or "invalid login credentials" in texto:
        return ErroCredenciais(detalhe=detalhe)
    if "user_already_exists" in codigo or "email_exists" in codigo or "already registered" in texto:
        return ErroJaCadastrado(detalhe=detalhe)
    if "weak_password" in codigo or "password should be" in texto:
        return ErroSenhaFraca(detalhe=detalhe)
    if s in (401, 403) and ("jwt" in texto or "bad_jwt" in codigo or s == 401):
        return ErroSessaoExpirada(detalhe=detalhe)
    if s in (400, 404, 409, 422):
        return ErroDados(detalhe=detalhe)
    return ErroGrupo(detalhe=detalhe)


def _sessao(d, agora):
    if not d.get("access_token") or not d.get("refresh_token"):
        raise ErroDados("Resposta de login incompleta do servidor.")
    u = d.get("user") or {}
    expira = d.get("expires_at") or (agora + int(d.get("expires_in") or 3600))
    return Sessao(d["access_token"], d["refresh_token"], float(expira), str(u.get("id", "")), str(u.get("email", "")))


class BackendSupabase:
    def __init__(self, url, chave_publica, cliente=None, relogio=time.time):
        self.url = url.rstrip("/")
        self._chave = chave_publica
        self._cliente = cliente or httpx.Client(timeout=TEMPO_LIMITE, verify=True, follow_redirects=False)
        self._agora = relogio

    # infraestrutura
    def _cab(self, sessao=None):
        h = {"apikey": self._chave, "Content-Type": "application/json"}
        if sessao is not None:
            h["Authorization"] = f"Bearer {sessao.access_token}"
        return h

    def _req(self, metodo, caminho, sessao=None, renovando=False, extra=None, **kw):
        h = self._cab(sessao)
        h.update(extra or {})
        try:
            r = self._cliente.request(metodo, self.url + caminho, headers=h, **kw)
        except httpx.TimeoutException as e:
            raise ErroRede(detalhe=f"tempo esgotado: {type(e).__name__}") from None
        except httpx.TransportError as e:
            raise ErroRede(detalhe=type(e).__name__) from None
        if r.status_code >= 400:
            raise _erro(r, renovando)
        return r

    def fechar(self):
        self._cliente.close()

    # Auth
    def cadastrar(self, email, senha, nome):
        nome = (nome or "").strip()[:NOME_MAX]
        r = self._req("POST", "/auth/v1/signup", json={"email": email, "password": senha,
                                                        "data": {"nome_exibicao": nome}})
        d = _json(r)
        if d.get("access_token"):
            return ResultadoCadastro(_sessao(d, self._agora()))
        return ResultadoCadastro(None)  # confirmação por e-mail pendente

    def entrar(self, email, senha):
        r = self._req("POST", "/auth/v1/token", params={"grant_type": "password"},
                      json={"email": email, "password": senha})
        return _sessao(_json(r), self._agora())

    def renovar(self, refresh_token):
        r = self._req("POST", "/auth/v1/token", params={"grant_type": "refresh_token"},
                      json={"refresh_token": refresh_token}, renovando=True)
        return _sessao(_json(r), self._agora())

    def sair(self, sessao):
        self._req("POST", "/auth/v1/logout", sessao=sessao)

    def reenviar_confirmacao(self, email):
        self._req("POST", "/auth/v1/resend", json={"type": "signup", "email": email})

    def recuperar_senha(self, email):
        self._req("POST", "/auth/v1/recover", json={"email": email})

    # Banco
    def perfil(self, sessao):
        r = self._req("GET", "/rest/v1/perfil", sessao=sessao,
                      params={"select": "id,nome_exibicao", "id": f"eq.{sessao.usuario_id}"})
        linhas = r.json()
        if not linhas:
            raise ErroDados("Perfil não encontrado no servidor.")
        return Perfil(linhas[0]["id"], linhas[0]["nome_exibicao"])

    def atualizar_nome(self, sessao, nome):
        r = self._req("PATCH", "/rest/v1/perfil", sessao=sessao, params={"id": f"eq.{sessao.usuario_id}"},
                      json={"nome_exibicao": nome}, extra={"Prefer": "return=representation"})
        linhas = r.json()
        if not linhas:
            raise ErroDados("Perfil não encontrado no servidor.")
        return Perfil(linhas[0]["id"], linhas[0]["nome_exibicao"])

    def excluir_conta(self, sessao):
        self._req("POST", "/rest/v1/rpc/excluir_minha_conta", sessao=sessao, json={})
