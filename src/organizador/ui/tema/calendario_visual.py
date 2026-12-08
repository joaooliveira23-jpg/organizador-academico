"""Paleta e regras visuais do Calendário SEM dependência de Qt (para poderem ser testadas). As cores das categorias
ficam aqui, na interface: o banco continua guardando só chave/nome/cor original."""

from organizador.ui.tema.icones import ICONE_TIPO
from organizador.ui.tema.paleta import P

CAL = dict(fundo=P["fundo"], fundo2="#101B2B", celula=P["painel"], controle=P["controle"], hover=P["hover"], borda=P["borda"],
           borda_suave="#223044", texto=P["tx"], texto2=P["tx2"], desab=P["tx3"], destaque=P["acao"], ciano=P["acao"],
           hoje_fundo="#142A3B", fora_fundo="#0F1827", popover_borda="#34465C")

# chave -> (nome curto, cor principal, fundo da etiqueta, ícone Phosphor de tema/icones.py). 'tarefa' não é categoria do banco, mas segue a mesma paleta.
CATEGORIAS = {
    "tarefa": ("Tarefas", "#22C55E", "#123C2C", ICONE_TIPO["tarefa"]),
    "prova": ("Provas", "#3B9FF3", "#123957", ICONE_TIPO["prova"]),
    "entrega": ("Entregas", "#A855F7", "#35234F", ICONE_TIPO["entrega"]),
    "academico": ("Acadêmicos", "#14B8A6", "#103C43", ICONE_TIPO["academico"]),
    "reuniao": ("Reuniões", "#EC4899", "#49233D", ICONE_TIPO["reuniao"]),
    "aula": ("Aulas", "#FACC15", "#403B20", ICONE_TIPO["aula"]),
    "pessoal": ("Pessoais", "#C084FC", "#3D2C50", ICONE_TIPO["pessoal"]),
    "feriado": ("Feriados", "#94A3B8", "#2C3B4E", ICONE_TIPO["feriado"]),
    "outro": ("Outros", "#F59E0B", "#45351E", ICONE_TIPO["outro"]),
}
ABREV_MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
ALTURA_ETIQUETA, ESPACO_ETIQUETA, TOPO_CELULA, BASE_CELULA = 22, 4, 32, 6


def mistura(a, b, t):
    """Mistura duas cores '#RRGGBB' (t = parcela de b)."""
    x = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    y = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(p * (1 - t) + q * t) for p, q in zip(x, y))


def estilo(chave, cor_banco=None):
    """(cor, fundo, ícone) da categoria. Categoria desconhecida (criada no futuro) usa a cor do banco com fundo derivado."""
    if chave in CATEGORIAS:
        _, cor, fundo, icone = CATEGORIAS[chave]
        return cor, fundo, icone
    cor = cor_banco or CAL["desab"]
    return cor, mistura(CAL["celula"], cor, 0.22), ICONE_TIPO["outro"]


def nome_curto(chave, nome_completo):
    return CATEGORIAS[chave][0] if chave in CATEGORIAS else nome_completo


def capacidade(altura, topo=TOPO_CELULA, alt=ALTURA_ETIQUETA, gap=ESPACO_ETIQUETA, base=BASE_CELULA):
    """Quantas etiquetas cabem na célula de `altura` px (nunca negativo). A célula não cresce com o número de itens."""
    livre = altura - topo - base
    return 0 if livre < alt else int((livre + gap) // (alt + gap))


def distribuir(total, cap):
    """(etiquetas visíveis, itens escondidos). Se não cabe tudo, uma linha vira '+N outros itens'."""
    if total <= cap:
        return total, 0
    visiveis = max(cap - 1, 0)
    return visiveis, total - visiveis


def texto_mais(n):
    return f"+{n} outro item" if n == 1 else f"+{n} outros itens"


def rotulo_dia(d):
    """Número do dia; dias de outros meses levam o mês abreviado ('30 nov', '1 jan')."""
    from datetime import date
    dt = date.fromisoformat(d["data"])
    return str(d["dia"]) if d["no_mes"] else f"{dt.day} {ABREV_MES[dt.month - 1]}"
