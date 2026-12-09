"""Salas do Estudos em Grupo (fase 3), SEM Qt; as telas chamam estes métodos numa thread separada.

Valida no app o que dá para validar antes de gastar uma requisição; as regras de verdade (papel, limites, convite
válido) ficam no servidor, que recusa qualquer coisa fora delas mesmo que o app seja alterado."""
import re

from organizador.grupo.backend.base import ErroDados, Permissoes
from organizador.ui.tema.icones import ICONE_CADASTRO  # mapa sem Qt: os mesmos ícones das disciplinas

ICONES_SALA = tuple(ICONE_CADASTRO)
ICONE_PADRAO = "livro"
COR_PADRAO = "#22BDF2"
_COR = re.compile(r"#[0-9A-Fa-f]{6}")
VALIDADES = (1, 3, 7, 14, 30)  # dias
USOS = (1, 5, 10, 25, 50)
_CODIGO = re.compile(r"[A-HJKMNP-Z2-9]{10}")


def normalizar_codigo(codigo):
    """'abcde fghjk' ou 'ABCDE-FGHJK' -> 'ABCDE-FGHJK'. Recusa formatos impossíveis sem chamar o servidor."""
    limpo = re.sub(r"[^A-Za-z0-9]", "", codigo or "").upper()
    if not _CODIGO.fullmatch(limpo):
        raise ErroDados("O código tem 10 letras e números, no formato ABCDE-FGHJK.")
    return f"{limpo[:5]}-{limpo[5:]}"


def validar_sala(nome, descricao, icone, cor):
    nome = " ".join((nome or "").split())
    descricao = (descricao or "").strip()
    if not 1 <= len(nome) <= 60:
        raise ErroDados("O nome da sala precisa ter de 1 a 60 caracteres.")
    if len(descricao) > 200:
        raise ErroDados("A descrição pode ter no máximo 200 caracteres.")
    icone = icone or ICONE_PADRAO
    if icone not in ICONES_SALA:
        raise ErroDados("Escolha um dos ícones da lista.")
    if not _COR.fullmatch(cor or ""):
        raise ErroDados("Cor inválida. Use o formato #RRGGBB.")
    return nome, descricao, icone, cor.upper()


class ServicoSalas:
    def __init__(self, conta):
        self.conta = conta

    def _b(self):
        backend, _ = self.conta._prepara()
        return backend, self.conta.sessao_valida()

    def minhas_salas(self):
        b, s = self._b()
        return b.minhas_salas(s)

    def criar(self, nome, descricao, icone, cor):
        dados = validar_sala(nome, descricao, icone, cor)
        b, s = self._b()
        return b.criar_sala(s, *dados)

    def editar(self, sala, nome, descricao, icone, cor):
        dados = validar_sala(nome, descricao, icone, cor)
        b, s = self._b()
        b.editar_sala(s, sala, *dados)

    def arquivar(self, sala, arquivar=True):
        b, s = self._b()
        b.arquivar_sala(s, sala, arquivar)

    def excluir(self, sala):
        b, s = self._b()
        b.excluir_sala(s, sala)

    def gerar_convite(self, sala, validade_dias=7, usos_max=10):
        if validade_dias not in VALIDADES or usos_max not in USOS:
            raise ErroDados("Escolha a validade e o número de usos nas listas.")
        b, s = self._b()
        return b.gerar_convite(s, sala, validade_dias, usos_max)

    def convites(self, sala):
        b, s = self._b()
        return b.convites(s, sala)

    def revogar_convite(self, convite):
        b, s = self._b()
        b.revogar_convite(s, convite)

    def entrar(self, codigo):
        codigo = normalizar_codigo(codigo)
        b, s = self._b()
        return b.entrar_por_convite(s, codigo)

    def sair(self, sala):
        b, s = self._b()
        b.sair_da_sala(s, sala)

    def membros(self, sala):
        b, s = self._b()
        return b.membros(s, sala)

    def remover(self, sala, usuario):
        b, s = self._b()
        b.remover_membro(s, sala, usuario)

    def definir_papel(self, sala, usuario, papel):
        b, s = self._b()
        b.definir_papel(s, sala, usuario, papel)

    def transferir(self, sala, novo_dono):
        b, s = self._b()
        b.transferir_sala(s, sala, novo_dono)

    def denunciar(self, sala, usuario, motivo):
        motivo = (motivo or "").strip()
        if not 5 <= len(motivo) <= 500:
            raise ErroDados("Descreva o motivo em 5 a 500 caracteres.")
        b, s = self._b()
        b.denunciar(s, sala, usuario, motivo)

    def historico(self, sala, limite=50):
        b, s = self._b()
        return b.historico(s, sala, limite)

    def permissoes(self, sala):
        b, s = self._b()
        return b.permissoes(s, sala)

    def salvar_permissoes(self, sala, p: Permissoes):
        b, s = self._b()
        return b.salvar_permissoes(s, sala, p)

    def detalhes(self, sala_id):
        """Tudo o que a tela da sala precisa, numa ida à thread: a sala (e a lista de salas, para o menu), membros,
        histórico recente, as próprias permissões e, para quem administra, os convites."""
        b, s = self._b()
        salas = b.minhas_salas(s)
        sala = next((x for x in salas if x.id == sala_id), None)
        if sala is None:
            raise ErroDados("Você não está mais nesta sala.")
        return dict(salas=salas, sala=sala, membros=b.membros(s, sala_id), historico=b.historico(s, sala_id, 30),
                    permissoes=b.permissoes(s, sala_id), convites=b.convites(s, sala_id) if sala.administra else [],
                    denuncias=b.denuncias(s, sala_id) if sala.papel == "dono" else [])


TEXTO_ATIVIDADE = {
    "sala_criada": "{ator} criou a sala",
    "sala_editada": "{ator} editou nome, descrição ou aparência",
    "sala_arquivada": "{ator} arquivou a sala",
    "sala_reativada": "{ator} reativou a sala",
    "entrou": "{ator} entrou na sala",
    "saiu": "{ator} saiu da sala",
    "removido": "{ator} removeu {alvo}",
    "convite_criado": "{ator} criou um convite",
    "convite_revogado": "{ator} revogou um convite",
    "dono_transferido": "{ator} transferiu a sala para {alvo}",
    "papel_alterado": "{ator} mudou o papel de {alvo} para {detalhe}",
}


def descrever(a):
    """Frase do histórico para uma Atividade (tipos desconhecidos viram uma frase neutra)."""
    modelo = TEXTO_ATIVIDADE.get(a.tipo, "{ator}: " + a.tipo)
    return modelo.format(ator=a.ator, alvo=a.alvo or "um ex-membro", detalhe=a.detalhe or "")
