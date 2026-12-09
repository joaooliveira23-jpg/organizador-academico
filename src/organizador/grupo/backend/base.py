"""Contrato entre o app e o servidor do Estudos em Grupo (SEM Qt, sem rede).

Telas e serviços só conhecem `BackendGrupo` e os tipos daqui. O Supabase é uma implementação (backend/supabase.py);
trocar de provedor no futuro é escrever outra implementação deste contrato, sem mexer nas telas."""
from dataclasses import dataclass, fields
from datetime import datetime
from typing import List, Optional, Protocol


CONVITE_INVALIDO = "Convite inválido, vencido ou já usado. Peça um novo código a quem te convidou."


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


@dataclass
class Sala:
    id: str
    nome: str
    descricao: str
    icone: str
    cor: str
    papel: str  # papel de quem pediu: dono, moderador ou membro
    membros: int
    criada_em: Optional[datetime] = None
    arquivada_em: Optional[datetime] = None

    @property
    def arquivada(self):
        return self.arquivada_em is not None

    @property
    def administra(self):  # pode convidar e remover membros comuns
        return self.papel in ("dono", "moderador")


@dataclass
class Membro:
    usuario_id: str
    nome: str
    cor: str
    icone: str
    papel: str
    entrou_em: Optional[datetime]
    sou_eu: bool


@dataclass
class Convite:
    id: str
    criado_em: Optional[datetime]
    expira_em: Optional[datetime]
    usos_max: int
    usos: int
    revogado_em: Optional[datetime] = None

    def situacao(self, agora: datetime):
        if self.revogado_em is not None:
            return "revogado"
        if self.expira_em is not None and self.expira_em <= agora:
            return "vencido"
        if self.usos >= self.usos_max:
            return "esgotado"
        return "ativo"


@dataclass
class Atividade:
    tipo: str
    ator: str
    alvo: Optional[str]
    detalhe: str
    criado_em: Optional[datetime]


@dataclass
class Denuncia:
    criado_em: Optional[datetime]
    denunciante_id: Optional[str]
    denunciado_id: Optional[str]
    motivo: str


@dataclass
class Permissoes:
    """O que este usuário compartilha numa sala. Tudo começa desligado."""
    tempo_total: bool = False
    tempo_disciplina: bool = False
    tarefas_qtd: bool = False
    status_estudo: bool = False
    metas: bool = False
    ranking: bool = False

    def como_dict(self):
        return {f.name: bool(getattr(self, f.name)) for f in fields(self)}

    @classmethod
    def de_dict(cls, d):
        return cls(**{f.name: bool(d.get(f.name, False)) for f in fields(cls)})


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


class ErroPermissao(ErroGrupo):
    mensagem = "Você não tem permissão para fazer isso."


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

    # salas (fase 3)
    def minhas_salas(self, sessao: Sessao) -> List[Sala]: ...

    def criar_sala(self, sessao: Sessao, nome: str, descricao: str, icone: str, cor: str) -> str: ...

    def editar_sala(self, sessao: Sessao, sala: str, nome: str, descricao: str, icone: str, cor: str) -> None: ...

    def arquivar_sala(self, sessao: Sessao, sala: str, arquivar: bool) -> None: ...

    def excluir_sala(self, sessao: Sessao, sala: str) -> None: ...

    def gerar_convite(self, sessao: Sessao, sala: str, validade_dias: int, usos_max: int) -> str: ...

    def convites(self, sessao: Sessao, sala: str) -> List[Convite]: ...

    def revogar_convite(self, sessao: Sessao, convite: str) -> None: ...

    def entrar_por_convite(self, sessao: Sessao, codigo: str) -> str: ...

    def sair_da_sala(self, sessao: Sessao, sala: str) -> None: ...

    def membros(self, sessao: Sessao, sala: str) -> List[Membro]: ...

    def remover_membro(self, sessao: Sessao, sala: str, usuario: str) -> None: ...

    def definir_papel(self, sessao: Sessao, sala: str, usuario: str, papel: str) -> None: ...

    def transferir_sala(self, sessao: Sessao, sala: str, novo_dono: str) -> None: ...

    def denunciar(self, sessao: Sessao, sala: str, usuario: str, motivo: str) -> None: ...

    def historico(self, sessao: Sessao, sala: str, limite: int = 50) -> List[Atividade]: ...

    def denuncias(self, sessao: Sessao, sala: str) -> List[Denuncia]: ...

    def permissoes(self, sessao: Sessao, sala: str) -> Permissoes: ...

    def salvar_permissoes(self, sessao: Sessao, sala: str, p: Permissoes) -> Permissoes: ...
