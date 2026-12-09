"""Conta do Estudos em Grupo (SEM Qt; as telas chamam estes métodos numa thread separada).

Estados (`estado()`):
- "desligado": o módulo está desligado em Configurações; nada de rede.
- "sem_servidor": ligado, mas o endereço do projeto e a chave pública ainda não foram informados.
- "desconectado": pronto para entrar ou criar conta.
- "conectado": há uma sessão válida em memória.
A senha nunca é guardada. O token de renovação fica no cofre do sistema; o de acesso, só em memória.
Estes métodos rodam fora da thread da interface, então só LEEM a configuração (cópia em memória); gravar o e-mail
usado fica a cargo da tela, depois da resposta (ver `ultimo_email`)."""
import re
import threading
import time

from organizador.grupo.backend.base import ErroDados, ErroGrupo, ErroSessaoExpirada

SENHA_MIN = 8
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
MARGEM_RENOVAR = 60  # segundos antes de expirar


def validar_email(email):
    email = (email or "").strip().lower()
    if not _EMAIL.fullmatch(email) or len(email) > 254:
        raise ErroDados("Informe um e-mail válido.")
    return email


def validar_senha(senha, confirmacao=None):
    if len(senha or "") < SENHA_MIN:
        raise ErroDados(f"A senha precisa ter pelo menos {SENHA_MIN} caracteres.")
    if not (re.search(r"[A-Za-z]", senha) and re.search(r"\d", senha)):
        raise ErroDados("Use letras e números na senha.")
    if confirmacao is not None and senha != confirmacao:
        raise ErroDados("As duas senhas não são iguais.")
    return senha


def validar_nome(nome):
    nome = " ".join((nome or "").split())
    if not 1 <= len(nome) <= 40:
        raise ErroDados("O nome de exibição precisa ter de 1 a 40 caracteres.")
    return nome


def _fabrica_padrao(url, chave):
    from organizador.grupo.backend.supabase import BackendSupabase  # import tardio (httpx)
    return BackendSupabase(url, chave)


def _cofre_padrao(url):
    from organizador.grupo.cofre import CofreSistema  # import tardio (keyring)
    return CofreSistema(url)


class ServicoConta:
    def __init__(self, config, fabrica_backend=_fabrica_padrao, fabrica_cofre=_cofre_padrao, relogio=time.time):
        self.config = config
        self._fabrica_backend, self._fabrica_cofre, self._agora = fabrica_backend, fabrica_cofre, relogio
        self._lock = threading.RLock()
        self._sessao = None
        self._chave_srv = None  # (url, chave) do backend/cofre atuais
        self._backend = self._cofre = None
        self.ultimo_email = None  # e-mail da última entrada/cadastro bem-sucedido, para a tela guardar

    # infraestrutura
    def _prepara(self):
        srv = self.config.servidor()
        if srv is None:
            raise ErroDados("Configure o servidor do grupo em Configurações.")
        if srv != self._chave_srv:  # servidor trocado: descarta sessão e clientes antigos
            self._sessao = None
            self._backend = self._fabrica_backend(*srv)
            self._cofre = self._fabrica_cofre(srv[0])
            self._chave_srv = srv
        return self._backend, self._cofre

    def estado(self):
        if not self.config.ligado():
            return "desligado"
        if self.config.servidor() is None:
            return "sem_servidor"
        if self._sessao is not None and self.config.servidor() == self._chave_srv:
            return "conectado"
        return "desconectado"

    @property
    def sessao(self):
        return self._sessao

    def _guardar(self, sessao):
        self._sessao = sessao
        self._cofre.gravar(sessao.refresh_token)
        self.ultimo_email = sessao.email or self.ultimo_email
        return sessao

    def _limpar_local(self):
        self._sessao = None
        if self._cofre is not None:
            self._cofre.apagar()

    # operações (chamadas fora da thread da interface)
    def tem_login_salvo(self):
        with self._lock:
            if self.estado() in ("desligado", "sem_servidor"):
                return False
            _, cofre = self._prepara()
            return bool(cofre.ler())

    def restaurar(self):
        """Retoma o login salvo, se houver. Devolve a sessão ou None. Sem internet, levanta ErroRede e mantém o
        token salvo para tentar de novo depois."""
        with self._lock:
            if self.estado() in ("desligado", "sem_servidor"):
                return None
            if self._sessao is not None:
                return self.sessao_valida()
            backend, cofre = self._prepara()
            rt = cofre.ler()
            if not rt:
                return None
            try:
                return self._guardar(backend.renovar(rt))
            except ErroSessaoExpirada:
                cofre.apagar()
                return None

    def sessao_valida(self):
        """Sessão com token de acesso válido por pelo menos 1 minuto (renova se preciso)."""
        with self._lock:
            if self._sessao is None:
                raise ErroSessaoExpirada()
            if self._sessao.expira_em - self._agora() > MARGEM_RENOVAR:
                return self._sessao
            backend, cofre = self._prepara()
            try:
                return self._guardar(backend.renovar(self._sessao.refresh_token))
            except ErroSessaoExpirada:
                self._limpar_local()
                raise

    def entrar(self, email, senha):
        with self._lock:
            email = validar_email(email)
            if not senha:
                raise ErroDados("Informe a senha.")
            backend, _ = self._prepara()
            return self._guardar(backend.entrar(email, senha))

    def cadastrar(self, nome, email, senha, confirmacao):
        """Devolve True se já entrou na conta, False se falta confirmar o e-mail."""
        with self._lock:
            nome, email = validar_nome(nome), validar_email(email)
            validar_senha(senha, confirmacao)
            backend, _ = self._prepara()
            r = backend.cadastrar(email, senha, nome)
            self.ultimo_email = email
            if r.sessao is not None:
                self._guardar(r.sessao)
                return True
            return False

    def reenviar_confirmacao(self, email):
        with self._lock:
            backend, _ = self._prepara()
            backend.reenviar_confirmacao(validar_email(email))

    def recuperar_senha(self, email):
        with self._lock:
            backend, _ = self._prepara()
            backend.recuperar_senha(validar_email(email))

    def perfil(self):
        with self._lock:
            backend, _ = self._prepara()
            return backend.perfil(self.sessao_valida())

    def atualizar_nome(self, nome):
        with self._lock:
            nome = validar_nome(nome)
            backend, _ = self._prepara()
            return backend.atualizar_nome(self.sessao_valida(), nome)

    def sair(self):
        """Sai da conta neste computador. Se o servidor não responder, sai mesmo assim (o token local é apagado)."""
        with self._lock:
            if self._cofre is None and self.config.servidor() is not None:
                self._prepara()
            s = self._sessao
            try:
                if s is not None and self._backend is not None:
                    self._backend.sair(s)
            except ErroGrupo:
                pass
            finally:
                self._limpar_local()

    def excluir_conta(self):
        """Apaga a conta e o perfil no servidor. Os dados do SQLite deste computador não são tocados."""
        with self._lock:
            backend, _ = self._prepara()
            backend.excluir_conta(self.sessao_valida())
            self._limpar_local()
            self.ultimo_email = None

