"""Paleta e regras de responsividade da Minha Semana, SEM Qt (testáveis em qualquer janela).
Todas as larguras/alturas são as da ÁREA DE CONTEÚDO da página (janela menos o menu lateral), não do monitor."""

from organizador.ui.tema.paleta import COR_PRIO, P  # noqa: F401  (COR_PRIO é reexportado)

S = dict(fundo=P["fundo"], lateral=P["lateral"], painel=P["painel"], cartao=P["cartao"], sec=P["controle"], borda=P["borda"],
         tx=P["tx"], tx2=P["tx2"], tx3=P["tx3"], acao=P["acao"], hoje=P["hoje"], ok=P["ok"], atencao=P["perigo"],
         anterior=P["ambar"], prazos=P["roxo"])

LARGURA_COLUNA_MIN = 86    # 7 colunas cabem até no tamanho mínimo da janela (900 px: 690 px de conteúdo)
LARGURA_ABREVIA = 118      # abaixo disso o nome do dia vira "Seg", "Ter"...
PAINEIS_LADO_A_LADO = 1000
ALTURA_3_ITENS = 860
GAP_COLUNAS = 8


def camada(largura):
    """'amplo' (>=1300, ex.: 1640/1920), 'medio' (>=1000, ex.: 1280/1366) ou 'pequeno'."""
    return "amplo" if largura >= 1300 else "medio" if largura >= 1000 else "pequeno"


def margens(largura):
    """(horizontal, vertical, espaço entre seções) — reduzidos em janelas menores."""
    return {"amplo": (24, 18, 14), "medio": (18, 14, 10), "pequeno": (14, 12, 10)}[camada(largura)]


def largura_coluna(largura):
    h, _v, _s = margens(largura)
    return (largura - 2 * h - 6 * GAP_COLUNAS) / 7


def abreviar_dias(largura):
    return largura_coluna(largura) < LARGURA_ABREVIA


def cabem_sete_dias(largura):
    return largura_coluna(largura) >= LARGURA_COLUNA_MIN


def paineis_lado_a_lado(largura):
    return largura >= PAINEIS_LADO_A_LADO


def itens_visiveis(altura):
    """Itens COMPLETOS iniciais em cada painel inferior; o resto vira '+ N ...' / 'Ver todas'."""
    return 3 if altura >= ALTURA_3_ITENS else 2


def filtros_em_segunda_linha(largura):
    return largura < 1000
