"""Backend em memória com o mesmo contrato do Supabase: usado nos testes e para desenvolver as telas sem internet.
Imita as regras do servidor que importam para o app (confirmação de e-mail, senha incorreta, token expirado)."""
import itertools
import time

from organizador.grupo.backend.base import (ErroCredenciais, ErroEmailNaoConfirmado, ErroRede, ErroSessaoExpirada,
                                            Perfil, ResultadoCadastro, Sessao)


class BackendFalso:
    def __init__(self, exige_confirmacao=True, relogio=time.time, validade=3600):
        self.exige_confirmacao, self._agora, self.validade = exige_confirmacao, relogio, validade
        self.usuarios = {}  # email -> dict(id, senha, nome, confirmado)
        self.refresh = {}  # refresh_token -> email
        self.offline = False
        self.chamadas = []
        self._n = itertools.count(1)

    def _checa(self, nome):
        self.chamadas.append(nome)
        if self.offline:
            raise ErroRede()

    def _nova(self, email):
        n = next(self._n)
        rt = f"rt-{n}"
        self.refresh[rt] = email
        u = self.usuarios[email]
        return Sessao(f"at-{n}", rt, self._agora() + self.validade, u["id"], email)

    def confirmar(self, email):  # simula o clique no link do e-mail
        self.usuarios[email]["confirmado"] = True

    def cadastrar(self, email, senha, nome):
        self._checa("cadastrar")
        if email in self.usuarios:  # o Supabase não revela se o e-mail existe quando há confirmação
            return ResultadoCadastro(None)
        self.usuarios[email] = dict(id=f"u{len(self.usuarios) + 1}", senha=senha, nome=nome or "Estudante",
                                    confirmado=not self.exige_confirmacao)
        return ResultadoCadastro(None if self.exige_confirmacao else self._nova(email))

    def entrar(self, email, senha):
        self._checa("entrar")
        u = self.usuarios.get(email)
        if not u or u["senha"] != senha:
            raise ErroCredenciais()
        if not u["confirmado"]:
            raise ErroEmailNaoConfirmado()
        return self._nova(email)

    def renovar(self, refresh_token):
        self._checa("renovar")
        email = self.refresh.pop(refresh_token, None)  # cada token de renovação vale uma vez
        if email is None or email not in self.usuarios:
            raise ErroSessaoExpirada()
        return self._nova(email)

    def _dono(self, sessao):
        if sessao.expira_em <= self._agora():
            raise ErroSessaoExpirada()
        return self.usuarios[sessao.email]

    def sair(self, sessao):
        self._checa("sair")
        self.refresh = {k: v for k, v in self.refresh.items() if v != sessao.email}

    def reenviar_confirmacao(self, email):
        self._checa("reenviar_confirmacao")

    def recuperar_senha(self, email):
        self._checa("recuperar_senha")

    def perfil(self, sessao):
        self._checa("perfil")
        u = self._dono(sessao)
        return Perfil(u["id"], u["nome"])

    def atualizar_nome(self, sessao, nome):
        self._checa("atualizar_nome")
        u = self._dono(sessao)
        u["nome"] = nome
        return Perfil(u["id"], nome)

    def excluir_conta(self, sessao):
        self._checa("excluir_conta")
        self._dono(sessao)
        del self.usuarios[sessao.email]
        self.sair(sessao)
