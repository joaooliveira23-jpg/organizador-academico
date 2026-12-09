"""Implementação do contrato `BackendGrupo` sobre o Supabase, só com HTTPS (httpx).

- Auth (`/auth/v1/...`): cadastro, login por e-mail e senha, renovação do token, logout, reenvio de confirmação e
  recuperação de senha.
- Banco (`/rest/v1/...`): tabela `perfil` e a função `excluir_minha_conta`, protegidas por RLS no servidor
  (servidor/supabase/migrations/0001_perfil.sql).
A chave pública vai no cabeçalho `apikey`; o token do usuário, em `Authorization: Bearer`. Senhas e tokens nunca
entram nas mensagens de erro."""
import time
from datetime import datetime

import httpx

from organizador.grupo.backend.base import (CONVITE_INVALIDO, Atividade, Convite, ErroCredenciais, ErroDados,
                                            ErroEmailNaoConfirmado, ErroGrupo, ErroJaCadastrado, ErroLimite,
                                            ErroPermissao, ErroRede, ErroSenhaFraca, ErroServidor,
                                            ErroSessaoExpirada, Denuncia, Membro, Perfil, Permissoes, ResultadoCadastro,
                                            Sala, Sessao)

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
    if codigo == "p0001" and d.get("message"):  # mensagem escrita em português pelas funções do servidor
        return ErroDados(str(d["message"]), detalhe=detalhe)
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
    if s == 403 or codigo == "42501":
        return ErroPermissao(detalhe=detalhe)
    if s in (400, 404, 409, 422):
        return ErroDados(detalhe=detalhe)
    return ErroGrupo(detalhe=detalhe)


def _sessao(d, agora):
    if not d.get("access_token") or not d.get("refresh_token"):
        raise ErroDados("Resposta de login incompleta do servidor.")
    u = d.get("user") or {}
    expira = d.get("expires_at") or (agora + int(d.get("expires_in") or 3600))
    return Sessao(d["access_token"], d["refresh_token"], float(expira), str(u.get("id", "")), str(u.get("email", "")))


def _data(v):
    """Data ISO do PostgREST (com fuso) -> datetime com fuso, ou None."""
    if not v:
        return None
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))


def _sala(d):
    return Sala(str(d["id"]), d["nome"], d.get("descricao") or "", d.get("icone") or "livro", d.get("cor") or "#22BDF2",
                d["papel"], int(d.get("membros") or 0), _data(d.get("criada_em")), _data(d.get("arquivada_em")))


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

    # Salas (fase 3): toda escrita passa por funções do servidor, que conferem papel, limites e validade
    def _rpc(self, sessao, nome, **args):
        r = self._req("POST", f"/rest/v1/rpc/{nome}", sessao=sessao, json=args)
        if r.status_code == 204 or not r.content:
            return None
        return r.json()

    def minhas_salas(self, sessao):
        return [_sala(d) for d in self._rpc(sessao, "minhas_salas") or []]

    def criar_sala(self, sessao, nome, descricao, icone, cor):
        return str(self._rpc(sessao, "criar_sala", nome=nome, descricao=descricao, icone=icone, cor=cor))

    def editar_sala(self, sessao, sala, nome, descricao, icone, cor):
        self._rpc(sessao, "editar_sala", sala=sala, nome=nome, descricao=descricao, icone=icone, cor=cor)

    def arquivar_sala(self, sessao, sala, arquivar):
        self._rpc(sessao, "arquivar_sala", sala=sala, arquivar=bool(arquivar))

    def excluir_sala(self, sessao, sala):
        self._rpc(sessao, "excluir_sala", sala=sala)

    def gerar_convite(self, sessao, sala, validade_dias, usos_max):
        return str(self._rpc(sessao, "gerar_convite", sala=sala, validade_dias=int(validade_dias),
                             usos_max=int(usos_max)))

    def convites(self, sessao, sala):
        r = self._req("GET", "/rest/v1/convite", sessao=sessao,
                      params={"select": "id,criado_em,expira_em,usos_max,usos,revogado_em", "sala_id": f"eq.{sala}",
                              "order": "criado_em.desc", "limit": "50"})
        return [Convite(str(d["id"]), _data(d["criado_em"]), _data(d["expira_em"]), int(d["usos_max"]),
                        int(d["usos"]), _data(d.get("revogado_em"))) for d in r.json()]

    def revogar_convite(self, sessao, convite):
        self._rpc(sessao, "revogar_convite", convite=convite)

    def entrar_por_convite(self, sessao, codigo):
        sala = self._rpc(sessao, "entrar_por_convite", codigo=codigo)
        if not sala:
            raise ErroDados(CONVITE_INVALIDO)
        return str(sala)

    def sair_da_sala(self, sessao, sala):
        self._rpc(sessao, "sair_da_sala", sala=sala)

    def membros(self, sessao, sala):
        return [Membro(str(d["usuario_id"]), d["nome_exibicao"], d["avatar_cor"], d["avatar_icone"], d["papel"],
                       _data(d.get("entrou_em")), bool(d["sou_eu"]))
                for d in self._rpc(sessao, "membros_da_sala", sala=sala) or []]

    def remover_membro(self, sessao, sala, usuario):
        self._rpc(sessao, "remover_membro", sala=sala, usuario=usuario)

    def definir_papel(self, sessao, sala, usuario, papel):
        self._rpc(sessao, "definir_papel", sala=sala, usuario=usuario, papel=papel)

    def transferir_sala(self, sessao, sala, novo_dono):
        self._rpc(sessao, "transferir_sala", sala=sala, novo_dono=novo_dono)

    def denunciar(self, sessao, sala, usuario, motivo):
        self._rpc(sessao, "denunciar", sala=sala, usuario=usuario, motivo=motivo)

    def historico(self, sessao, sala, limite=50):
        return [Atividade(d["tipo"], d["ator"], d.get("alvo"), d.get("detalhe") or "", _data(d.get("criado_em")))
                for d in self._rpc(sessao, "historico_da_sala", sala=sala, limite=int(limite)) or []]

    def denuncias(self, sessao, sala):
        r = self._req("GET", "/rest/v1/denuncia", sessao=sessao,
                      params={"select": "criado_em,denunciante_id,denunciado_id,motivo", "sala_id": f"eq.{sala}",
                              "order": "criado_em.desc", "limit": "50"})
        return [Denuncia(_data(d["criado_em"]), d.get("denunciante_id"), d.get("denunciado_id"), d["motivo"])
                for d in r.json()]

    def permissoes(self, sessao, sala):
        r = self._req("GET", "/rest/v1/permissao", sessao=sessao,
                      params={"select": "*", "sala_id": f"eq.{sala}", "usuario_id": f"eq.{sessao.usuario_id}"})
        linhas = r.json()
        if not linhas:
            raise ErroDados("Você não é membro desta sala.")
        return Permissoes.de_dict(linhas[0])

    def salvar_permissoes(self, sessao, sala, p):
        r = self._req("PATCH", "/rest/v1/permissao", sessao=sessao, extra={"Prefer": "return=representation"},
                      params={"sala_id": f"eq.{sala}", "usuario_id": f"eq.{sessao.usuario_id}"}, json=p.como_dict())
        linhas = r.json()
        if not linhas:
            raise ErroDados("Você não é membro desta sala.")
        return Permissoes.de_dict(linhas[0])
