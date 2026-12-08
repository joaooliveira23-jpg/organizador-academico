"""Regras da aba Disciplinas e Categorias SEM Qt (testáveis): paleta, ícones, busca, filtro, texto dos cartões e camadas de
largura. A tela só desenha o que sai daqui; nenhuma regra de negócio é alterada."""
import unicodedata

from organizador.ui.tema.icones import ICONE_CADASTRO
from organizador.ui.tema.semana_visual import S  # noqa: F401  (paleta única das telas reformuladas)

PALETA = ("#22BDF2", "#3B82F6", "#6366F1", "#A879FF", "#EC4899", "#F87171", "#FB923C", "#FBBF24", "#22C55E", "#14B8A6",
          "#94A3B8", "#64748B")
# chave gravada no banco -> (arquivo Phosphor, nome mostrado). A ordem define a grade do seletor de ícones.
ICONES = {k: (ICONE_CADASTRO[k], nome) for k, nome in (
    ("livro", "Livro"), ("calculadora", "Calculadora"), ("computador", "Computador"), ("codigo", "Código"),
    ("grafico", "Gráfico"), ("camadas", "Camadas"), ("formatura", "Formatura"), ("documento", "Documento"),
    ("ciencia", "Ciência"), ("engenharia", "Engenharia"), ("etiqueta", "Etiqueta"), ("estrela", "Estrela"),
    ("relogio", "Relógio"))}
ICONES_DISCIPLINA = tuple(list(ICONES)[:10])
ICONES_CATEGORIA = tuple(ICONES)
ICONE_PADRAO_DISCIPLINA, ICONE_PADRAO_CATEGORIA = "livro", "etiqueta"
ESTADOS = (("ativas", "Ativas"), ("arquivadas", "Arquivadas"), ("todas", "Todas"))
VAZIO = {"nenhuma": "Nenhuma disciplina cadastrada", "selecione": "Selecione uma disciplina para visualizar suas informações.",
         "sem_categorias": "Nenhuma categoria utilizada nas tarefas desta disciplina.",
         "sem_tarefas": "Esta disciplina ainda não possui tarefas.", "sem_descricao": "Nenhuma descrição cadastrada.",
         "sem_resultado": "Nenhuma disciplina encontrada."}


def icone(chave, padrao=ICONE_PADRAO_DISCIPLINA):
    """Arquivo Phosphor do ícone gravado; vazio ou desconhecido cai no ícone padrão."""
    return ICONES.get(chave or padrao, ICONES[padrao])[0]


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").casefold()) if unicodedata.category(c) != "Mn")


def casa_busca(d, q):
    """Busca sem acento/caixa SÓ em campos reais: nome, código, professor e semestre."""
    q = _norm(q).strip()
    return not q or any(q in _norm(d.get(k)) for k in ("nome", "codigo", "professor", "periodo_letivo"))


def filtrar(discs, q="", estado="ativas"):
    out = []
    for d in discs:
        if estado == "ativas" and d.get("arquivada") or estado == "arquivadas" and not d.get("arquivada"):
            continue
        if casa_busca(d, q):
            out.append(d)
    return out


def rotulo_secundario(d):
    """'2026.2 · CAL101' — só as partes que existem (nada de placeholder)."""
    return " · ".join(p for p in ((d.get("periodo_letivo") or "").strip(), (d.get("codigo") or "").strip()) if p)


def texto_tarefas(n):
    return f"{n} tarefa" if n == 1 else f"{n} tarefas"


def texto_percentual(resumo):
    return "—" if resumo["percentual"] is None else f"{resumo['percentual']}%"


def valor_barra(resumo):
    return resumo["percentual"] or 0


def selecao_apos(discs_visiveis, atual):
    """Mantém a seleção se ainda estiver visível; senão a primeira; lista vazia → None (estado 'selecione')."""
    ids = [d["id"] for d in discs_visiveis]
    if atual in ids:
        return atual
    return ids[0] if ids else None


# ---------------- camadas de largura (largura da PÁGINA, sem a barra lateral) ----------------
def camada(w):
    return "ampla" if w >= 1300 else "media" if w >= 900 else "compacta"


def margens(w):
    return {"ampla": (24, 20, 14), "media": (18, 16, 12), "compacta": (14, 12, 10)}[camada(w)]  # (horiz, vert, espaço)


def proporcao(w):
    """(lista, detalhe) em partes; a lista tem largura mínima/máxima na tela. Compacta empilha (None)."""
    return {"ampla": (35, 65), "media": (36, 64), "compacta": None}[camada(w)]


def painel_lista_lado_a_lado(w):
    return camada(w) != "compacta"


PAD_PAINEL = 36  # preenchimento horizontal interno dos painéis (18 + 18)
LISTA_MIN = 300


def larguras(w):
    """(largura da lista, largura ÚTIL do detalhe) para uma página de largura w. Empilhado: ambos ocupam a largura toda."""
    mh, _, sp = margens(w)
    util = max(w - 2 * mh, 0)
    p = proporcao(w)
    if not p:
        return util, max(util - PAD_PAINEL, 0)
    lista = max(util * p[0] / 100, LISTA_MIN)
    return lista, max(util - lista - sp - PAD_PAINEL, 0)


def altura_lista_compacta(h):
    """Altura máxima do painel de disciplinas quando empilhado (rola por dentro); nunca mais que ~40% da página."""
    return max(150, min(260, int(h * 0.40)))


def colunas_info(wd):
    """Cartões Professor/Semestre/Cor conforme a largura do PAINEL de detalhe."""
    return 3 if wd >= 560 else 2 if wd >= 400 else 1


def colunas_categorias(wd):
    return 3 if wd >= 780 else 2 if wd >= 470 else 1


def acoes_em_linha(wd):
    return wd >= 520


def grade(n, colunas):
    """Posições (linha, coluna) de n itens em `colunas` colunas."""
    return [(i // colunas, i % colunas) for i in range(max(n, 0))]


def titulo_lista(n):
    return f"Disciplinas ({n})"
