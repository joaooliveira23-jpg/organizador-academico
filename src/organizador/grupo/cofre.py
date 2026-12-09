"""Onde o token de renovação do login fica guardado.

No Windows, `CofreSistema` usa o Cofre de Credenciais (via `keyring`), protegido pela conta do usuário do Windows.
`CofreMemoria` é usado nos testes. Nenhum dos dois grava o token no SQLite nem em arquivo de texto."""
from urllib.parse import urlparse

SERVICO = "OrganizadorAcademico"


def _usuario(url):
    return f"grupo:{urlparse(url).hostname}"


class CofreIndisponivel(RuntimeError):
    """O sistema não tem um cofre de credenciais utilizável."""


class CofreSistema:
    def __init__(self, url):
        import keyring  # import tardio: só carrega quando a conta de grupo é usada
        from keyring.errors import KeyringError
        self._k, self._erro, self._u = keyring, KeyringError, _usuario(url)
        nome = type(keyring.get_keyring()).__module__
        if "fail" in nome or "null" in nome:
            raise CofreIndisponivel("Não há cofre de credenciais disponível neste sistema.")

    def ler(self):
        try:
            return self._k.get_password(SERVICO, self._u)
        except self._erro as e:
            raise CofreIndisponivel(str(e)) from e

    def gravar(self, token):
        try:
            self._k.set_password(SERVICO, self._u, token)
        except self._erro as e:
            raise CofreIndisponivel(str(e)) from e

    def apagar(self):
        try:
            self._k.delete_password(SERVICO, self._u)
        except self._erro:
            pass  # já não existia


class CofreMemoria:
    def __init__(self, token=None):
        self.token = token

    def ler(self):
        return self.token

    def gravar(self, token):
        self.token = token

    def apagar(self):
        self.token = None
