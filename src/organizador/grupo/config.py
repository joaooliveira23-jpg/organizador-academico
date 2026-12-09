"""Configuração local do Estudos em Grupo, guardada na tabela `configuracao` (SEM Qt, sem rede, testável).

Guarda só dados não secretos: se o módulo está ligado, o endereço do projeto Supabase, a chave PÚBLICA, o e-mail da
última conta usada (para mostrar na tela) e um identificador aleatório deste computador. O token de login fica no
Cofre de Credenciais do Windows (ver cofre.py), nunca aqui."""
import base64
import json
import re
import uuid
from urllib.parse import urlparse

CHAVE_LIGADO = "grupo.ligado"
CHAVE_URL = "grupo.url"
CHAVE_PUBLICA = "grupo.chave_publica"
CHAVE_EMAIL = "grupo.email"
CHAVE_DISPOSITIVO = "grupo.dispositivo_id"

_HOSTS_LOCAIS = {"localhost", "127.0.0.1", "::1"}


class ConfigInvalida(ValueError):
    """Valor recusado na configuração; a mensagem já vem pronta para mostrar ao usuário."""


def _payload_jwt(chave):
    """Papel (`role`) de uma chave antiga do Supabase no formato JWT, ou None se não for um JWT legível."""
    partes = chave.split(".")
    if len(partes) != 3:
        return None
    try:
        corpo = partes[1] + "=" * (-len(partes[1]) % 4)
        return json.loads(base64.urlsafe_b64decode(corpo)).get("role")
    except (ValueError, json.JSONDecodeError, UnicodeDecodeError, AttributeError):
        return None


def validar_chave_publica(chave):
    """Aceita só a chave pública: `sb_publishable_...` (formato atual) ou o JWT antigo com papel `anon`.
    Recusa a chave secreta (`sb_secret_...` ou JWT `service_role`), que daria controle total do banco a quem
    abrisse o app."""
    chave = (chave or "").strip()
    if not chave:
        raise ConfigInvalida("Informe a chave pública do projeto.")
    if chave.startswith("sb_secret_"):
        raise ConfigInvalida("Esta é a chave SECRETA do projeto. Use a chave pública (publishable), "
                             "que começa com sb_publishable_.")
    if chave.startswith("sb_publishable_"):
        if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_\-]{10,}", chave):
            raise ConfigInvalida("A chave pública parece incompleta. Copie-a de novo do painel do Supabase.")
        return chave
    papel = _payload_jwt(chave)
    if papel == "service_role":
        raise ConfigInvalida("Esta é a chave service_role (administrativa). Use a chave pública (anon ou "
                             "publishable).")
    if papel == "anon":
        return chave
    raise ConfigInvalida("Chave não reconhecida. Use a chave pública (publishable), que começa com sb_publishable_.")


def validar_url(url):
    """Endereço do projeto: https://<projeto>.supabase.co, ou http://localhost:<porta> para testes locais."""
    url = (url or "").strip().rstrip("/")
    if not url:
        raise ConfigInvalida("Informe o endereço do projeto.")
    p = urlparse(url)
    local = p.hostname in _HOSTS_LOCAIS
    if p.scheme != "https" and not (p.scheme == "http" and local):
        raise ConfigInvalida("O endereço precisa começar com https:// (http:// só para um servidor local de testes).")
    if not p.hostname or p.path not in ("", "/") or p.query or p.fragment:
        raise ConfigInvalida("Use só o endereço base do projeto, por exemplo https://abcdefgh.supabase.co")
    return url


class ConfigGrupo:
    """Leituras vêm de uma cópia em memória (podem ser feitas de qualquer thread); gravações vão ao SQLite e só
    podem ser feitas na thread da interface, a dona da conexão."""

    def __init__(self, conn):
        self.c = conn
        self._valores = {r["chave"]: r["valor"] for r in
                         conn.execute("SELECT chave, valor FROM configuracao WHERE chave LIKE 'grupo.%'")}

    def _ler(self, chave):
        return self._valores.get(chave)

    def _gravar(self, chave, valor):
        if valor is None:
            self._valores.pop(chave, None)
        else:
            self._valores[chave] = str(valor)
        if valor is None:
            self.c.execute("DELETE FROM configuracao WHERE chave=?", (chave,))
        else:
            self.c.execute("INSERT INTO configuracao(chave, valor) VALUES(?, ?) "
                           "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", (chave, str(valor)))
        self.c.commit()

    # ligado / desligado
    def ligado(self) -> bool:
        return self._ler(CHAVE_LIGADO) == "1"

    def definir_ligado(self, on: bool):
        self._gravar(CHAVE_LIGADO, "1" if on else "0")

    # servidor
    def servidor(self):
        """(url, chave pública) ou None se ainda não configurado."""
        url, chave = self._ler(CHAVE_URL), self._ler(CHAVE_PUBLICA)
        return (url, chave) if url and chave else None

    def definir_servidor(self, url, chave):
        url, chave = validar_url(url), validar_chave_publica(chave)
        self._gravar(CHAVE_URL, url)
        self._gravar(CHAVE_PUBLICA, chave)
        return url, chave

    def limpar_servidor(self):
        for k in (CHAVE_URL, CHAVE_PUBLICA, CHAVE_EMAIL):
            self._gravar(k, None)

    # conta (só o e-mail, para mostrar; nunca senha ou token)
    def email(self):
        return self._ler(CHAVE_EMAIL)

    def definir_email(self, email):
        self._gravar(CHAVE_EMAIL, email)

    def dispositivo_id(self) -> str:
        """Identificador aleatório deste computador (usado nas próximas fases para somar resumos de 2 PCs)."""
        d = self._ler(CHAVE_DISPOSITIVO)
        if not d:
            d = str(uuid.uuid4())
            self._gravar(CHAVE_DISPOSITIVO, d)
        return d
