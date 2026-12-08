"""Regras da aba Tarefas SEM Qt (testáveis): indicadores, filtros rápidos, prazo relativo, busca, ordenação e camadas de
largura. A tela só desenha o que sai daqui; nenhuma regra de negócio das tarefas é alterada."""
import unicodedata
from datetime import date

from organizador.ui.tema.semana_visual import COR_PRIO, S

ABERTAS = ("a_fazer", "em_andamento")
from organizador.ui.tema.paleta import COR_STATUS, P  # noqa: E402,F401
from organizador.ui.tema.icones import ICONE_STATUS, ICONE_TIPO  # noqa: E402,F401  (ícones Phosphor, mapa único)
NOME_STATUS = {"a_fazer": "A fazer", "em_andamento": "Em andamento", "concluida": "Concluída", "cancelada": "Cancelada"}
NOME_PRIO = {"alta": "Alta", "media": "Média", "baixa": "Baixa"}
RAPIDOS = (("todas", "Todas", "todas", P["tx2"]), ("pendentes", "Pendentes", "pendentes", P["acao"]),
           ("concluidas", "Concluídas", "concluidas", P["ok"]), ("atrasadas", "Atrasadas", "atrasada", P["perigo"]))
ORDENS = (("prazo", "Prazo mais próximo"), ("prioridade", "Prioridade"), ("nome", "Nome"), ("disciplina", "Disciplina"),
          ("status", "Status"), ("criacao", "Data de criação"))
_PRIO = {"alta": 0, "media": 1, "baixa": 2}
_STATUS = {"em_andamento": 0, "a_fazer": 1, "concluida": 2, "cancelada": 3}
MAX_CARTOES = 150  # cartões criados de uma vez; o resto vem em "Mostrar mais" (desempenho com listas extensas)


def atrasada(t, hoje):
    """Atrasada = pendente (a fazer/em andamento) cujo prazo já passou. Concluída nunca é atrasada."""
    return bool(t["prazo"]) and t["status"] in ABERTAS and t["prazo"] < hoje


def etiqueta_status(t, hoje):
    """Regra única de hierarquia dos cartões: o status só aparece quando acrescenta informação.
    Atrasada -> ("Atrasada", cor de perigo, ícone); "a fazer" no prazo -> None (é o estado padrão, não precisa de etiqueta);
    os demais -> (nome, cor, ícone) do status."""
    if atrasada(t, hoje):
        return "Atrasada", P["perigo"], "atrasada"
    if t["status"] == "a_fazer":
        return None
    return NOME_STATUS[t["status"]], COR_STATUS[t["status"]], ICONE_STATUS[t["status"]]


def indicadores(tarefas, hoje):
    """Totais das tarefas REAIS fora da lixeira (quem chama passa a lista sem lixeira). Atrasadas são um subconjunto de
    pendentes: os conjuntos se sobrepõem de propósito."""
    return {"total": len(tarefas), "concluidas": sum(t["status"] == "concluida" for t in tarefas),
            "pendentes": sum(t["status"] in ABERTAS for t in tarefas), "atrasadas": sum(atrasada(t, hoje) for t in tarefas)}


def passa_rapido(t, chave, hoje):
    return (chave == "todas" or (chave == "pendentes" and t["status"] in ABERTAS) or (chave == "concluidas" and t["status"] == "concluida")
            or (chave == "atrasadas" and atrasada(t, hoje)))


def contagens_rapidas(tarefas, hoje):
    return {k: sum(passa_rapido(t, k, hoje) for t in tarefas) for k, *_ in RAPIDOS}


def rapido_de_status(valor):
    """Converte o filtro vindo da tela Início ('abertas', 'atrasadas', 'concluida', None...) em (rápido, status detalhado)."""
    if valor == "abertas":
        return "pendentes", None
    if valor == "atrasadas":
        return "atrasadas", None
    if valor == "concluida":
        return "concluidas", None
    return "todas", valor


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").casefold()) if unicodedata.category(c) != "Mn")


def casa_busca(t, q, nome_disciplina=""):
    """Busca sem acento/maiúsculas em título, descrição e disciplina."""
    q = _norm(q.strip())
    return not q or any(q in _norm(x) for x in (t["titulo"], t.get("descricao"), nome_disciplina))


def plural(n, s, p):
    return f"{n} {s if n == 1 else p}"


def prazo_info(t, hoje):
    """(data completa, relativo, estado). estado: 'sem' | 'normal' | 'hoje' | 'atrasado' | 'concluida'. Calculado na hora."""
    if not t["prazo"]:
        return "Sem prazo", "", "sem"
    dt = date.fromisoformat(t["prazo"])
    txt = f"{dt:%d/%m/%Y}" + (f" {t['hora']}" if t.get("hora") else "")
    if t["status"] == "concluida":
        c = (t.get("concluida_em") or "")[:10]
        return txt, (f"Concluída em {date.fromisoformat(c):%d/%m}" if c else "Concluída"), "concluida"
    d = (dt - date.fromisoformat(hoje)).days
    if t["status"] == "cancelada":
        return txt, "Cancelada", "normal"
    if d < 0:
        return txt, f"Atrasada há {plural(-d, 'dia', 'dias')}", "atrasado"
    if d == 0:
        return txt, "Hoje", "hoje"
    return txt, "Amanhã" if d == 1 else f"Em {d} dias", "normal"


def ordenar(tarefas, chave, nomes):
    """`nomes` = {disciplina_id: nome}. 'prazo' mantém a ordem do repositório (prazo, prioridade, id), mas com as
    concluídas/canceladas no fim: o que ainda precisa ser feito vem primeiro. As demais ordenações são estáveis."""
    if chave == "prazo":
        return sorted(tarefas, key=lambda t: t["status"] not in ABERTAS)  # sorted é estável: preserva a ordem de cada grupo
    if chave == "prioridade":
        k = lambda t: (_PRIO[t["prioridade"]], t["prazo"] is None, t["prazo"] or "", t["id"])
    elif chave == "nome":
        k = lambda t: (_norm(t["titulo"]), t["id"])
    elif chave == "disciplina":
        k = lambda t: (t["disciplina_id"] is None, _norm(nomes.get(t["disciplina_id"], "")), t["id"])
    elif chave == "status":
        k = lambda t: (_STATUS[t["status"]], t["prazo"] is None, t["prazo"] or "", t["id"])
    elif chave == "criacao":
        k = lambda t: (t.get("criado_em") or "", t["id"])
        return sorted(tarefas, key=k, reverse=True)  # mais recentes primeiro
    else:
        raise ValueError("Ordenação desconhecida.")
    return sorted(tarefas, key=k)


def selecao_intervalo(ordem, ancora, destino):
    """Shift+clique: ids entre a âncora e o destino na ordem exibida (inclusive)."""
    if ancora not in ordem or destino not in ordem:
        return [destino] if destino in ordem else []
    a, b = sorted((ordem.index(ancora), ordem.index(destino)))
    return ordem[a:b + 1]


def texto_selecao(n):
    return "Nenhuma tarefa selecionada" if n == 0 else "1 tarefa selecionada" if n == 1 else f"{n} tarefas selecionadas"


def acoes_habilitadas(selecionadas, lixeira):
    """Quais botões da barra inferior ficam ativos. Editar só com UMA seleção; as demais valem para uma ou mais."""
    n = len(selecionadas)
    if lixeira:
        return {"restaurar": n > 0, "excluir": n > 0}
    return {"editar": n == 1, "alternar": n > 0, "adiar": n > 0, "duplicar": n > 0, "lixeira": n > 0}


def rotulo_alternar(selecionadas):
    """'Reabrir' só quando TODAS as selecionadas estão concluídas; senão 'Concluir'."""
    return "Reabrir" if selecionadas and all(t["status"] == "concluida" for t in selecionadas) else "Concluir"


# ---- camadas de largura (área de conteúdo, sem o menu lateral)
def camada(largura):
    return "amplo" if largura >= 1100 else "medio" if largura >= 800 else "pequeno"


def margens(largura):
    return {"amplo": (24, 18, 14), "medio": (18, 14, 12), "pequeno": (14, 12, 10)}[camada(largura)]


def cartao_duas_linhas(largura):
    """Janela pequena: prazo, prioridade e status descem para uma segunda linha do cartão (sem cortar nada)."""
    return largura < 800


def altura_cartao(largura):
    return {"amplo": 68, "medio": 60, "pequeno": 0}[camada(largura)]  # 0 = adaptável ao conteúdo


def cabecalho_em_duas_linhas(largura):
    return largura < 980


def filtros_em_duas_linhas(largura):
    return largura < 900


def indicadores_compactos(largura):
    return largura < 1100


# proporções internas do cartão (stretch): ícone | nome | prazo | prioridade | status | menu
PROPORCOES = (7, 43, 17, 13, 15, 5)
