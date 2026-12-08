"""Regras de apresentação da aba Estatísticas SEM Qt (testáveis), no mesmo formato de semana_visual, tarefas_visual e
disciplinas_visual: larguras de quebra, alturas de controle, cores por estado e os textos da tela. A tela só desenha o
que sai daqui; os números vêm do EstatisticasServico."""
from organizador.ui.tema.paleta import P

# larguras (px da área de conteúdo) a partir das quais os blocos ficam lado a lado
GRAFICOS_LADO_A_LADO = 900     # visão geral: Tempo por dia | Por disciplina
HISTORICO_LADO_A_LADO = 980    # histórico: lista | detalhes do registro (como a aba Disciplinas)
CARTAO_MIN = 270               # cartões de número da visão geral
CARTAO_MIN_DETALHE = 290       # cartões de número do detalhe

# alturas: as mesmas das outras abas (Minha Semana e Tarefas)
ALTURA_CONTROLE = 36           # setas, combos e botões de filtro
ALTURA_ACAO = 40               # botão principal do cabeçalho
MARGENS_PAGINA = (24, 18, 24, 16)
ESPACO_PAGINA = 12

# cores por estado
COR_TENDENCIA = {"aumento": P["ok"], "reducao": P["ambar"], "estavel": P["tx2"]}
TOM_TENDENCIA = {"aumento": "ok", "reducao": "ambar", "estavel": "mut"}
DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]

SUB = {"geral": "Acompanhe seu tempo de estudo.", "detalhe": "Tempo de estudo da disciplina",
       "historico": "Consulte seus registros de estudo."}
VAZIO = {"periodo": "Nenhum registro de estudo neste período.",
         "futuro": "Este período ainda não começou.",
         "filtros": "Nenhum registro de estudo com estes filtros.",
         "disciplinas": "Sem tempo registrado neste período. Use Registrar estudo ou a aba Foco.",
         "atividades": "Sem tempo registrado nesta disciplina no período atual.",
         "selecione": "Selecione um registro na lista para ver os detalhes."}
NOTA_CORRIGIR = {True: "Corrige data, horário, duração, alvo e notas com as mesmas validações do cadastro.",
                 False: "Sessões cronometradas mantêm o tempo e os horários medidos; só lançamentos manuais podem ser corrigidos."}


def colunas(largura, minimo, n):
    """Quantos cartões cabem lado a lado (pelo menos 1, no máximo n)."""
    return max(1, min(n, int(largura // minimo)))
