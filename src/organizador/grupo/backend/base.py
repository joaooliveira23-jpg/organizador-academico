"""Contrato entre o app e o servidor do Estudos em Grupo (SEM Qt, sem rede).

Telas e serviços só conhecem `BackendGrupo` e os tipos daqui. O Supabase é uma implementação (backend/supabase.py);
trocar de provedor no futuro é escrever outra implementação deste contrato, sem mexer nas telas."""
from dataclasses import dataclass
from typing import Optional, Protocol


@dataclass
class Sessao:
    access_token: str
    refresh_token: str
    expira_em: float  # epoch (segundos)
    usuario_id: str
    email: str


@dataclass
class ResultadoCadastro:
    sessao: Optional[Sessao]  # None quando o servidor exige confirmação por e-mail antes do primeiro login

    @property
    def precisa_confirmar(self):
        return self.sessao is None


@dataclass
class Perfil:
    id: str
    nome_exibicao: str


class ErroGrupo(Exception):
    """Erro com mensagem pronta para o usuário (em português, sem detalhes técnicos)."""
    mensagem = "Não foi possível concluir a operação."

    def __init__(self, mensagem=None, detalhe=None):
        super().__init__(mensagem or self.mensagem)
        self.mensagem = mensagem or self.mensagem
        self.detalhe = detalhe  # texto técnico, para registro; nunca contém senha ou token


class ErroRede(ErroGrupo):
    mensagem = "Sem conexão com o servidor. Verifique a internet; o resto do programa continua funcionando."


class ErroServidor(ErroGrupo):
    mensagem = ("O servidor do grupo não respondeu. Ele pode estar pausado por inatividade ou em manutenção; "
                "tente de novo em alguns minutos.")


class ErroLimite(ErroGrupo):
    mensagem = "Muitas tentativas em pouco tempo. Aguarde alguns minutos e tente de novo."


class ErroCredenciais(ErroGrupo):
    mensagem = "E-mail ou senha incorretos."


class ErroEmailNaoConfirmado(ErroGrupo):
    mensagem = "Este e-mail ainda não foi confirmado. Abra o link que enviamos e depois entre de novo."


class ErroJaCadastrado(ErroGrupo):
    mensagem = "Já existe uma conta com este e-mail. Use Entrar, ou Esqueci minha senha."


class ErroSenhaFraca(ErroGrupo):
    mensagem = "Senha fraca. Use pelo menos 8 caracteres, misturando letras e números."


class ErroSessaoExpirada(ErroGrupo):
    mensagem = "Sua sessão expirou. Entre de novo."


class ErroDados(ErroGrupo):
    mensagem = "O servidor recusou os dados enviados."


class BackendGrupo(Protocol):
    def cadastrar(self, email: str, senha: str, nome: str) -> ResultadoCadastro: ...

    def entrar(self, email: str, senha: str) -> Sessao: ...

    def renovar(self, refresh_token: str) -> Sessao: ...

    def sair(self, sessao: Sessao) -> None: ...

    def reenviar_confirmacao(self, email: str) -> None: ...

    def recuperar_senha(self, email: str) -> None: ...

    def perfil(self, sessao: Sessao) -> Perfil: ...

    def atualizar_nome(self, sessao: Sessao, nome: str) -> Perfil: ...

    def excluir_conta(self, sessao: Sessao) -> None: ...
