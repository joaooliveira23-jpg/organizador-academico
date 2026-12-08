"""Paleta e regras visuais da aba Foco, SEM Qt (testáveis). Os valores de tempo vêm sempre do FocoServico."""

from organizador.ui.tema.paleta import P

F = dict(fundo=P["fundo"], fundo_imersivo="#060D18", lateral=P["lateral"], cartao=P["painel"], sec=P["controle"], borda=P["borda"],
         tx=P["tx"], tx2=P["tx2"], ciano=P["acao"], ciano_lum="#00CFE8", turquesa="#2DD4BF", verde=P["ok"],
         ambar=P["ambar"], roxo=P["roxo"], verm=P["perigo"], trilho="#1B2F47")
ROTULO_TIPO = {"foco": "Foco", "pausa_curta": "Pausa curta", "pausa_longa": "Pausa longa"}


def hms(s):
    """00:00:00 (cronômetro livre)."""
    s = max(0, int(s))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def mmss(s):
    s = max(0, int(s))
    return f"{s // 60:02d}:{s % 60:02d}"


def marcador(a, modo=None):
    """Texto do cronômetro de uma sessão ativa (dict de FocoServico.ativa): livre = progressivo, pomodoro = regressivo."""
    return hms(a["exibir_s"]) if a["modo"] == "livre" else mmss(a["exibir_s"])


def tempo_curto(s):
    """'25 min', '2 h 15 min', '1 h', '45 s' — formato dos indicadores."""
    s = int(s)
    if 0 < s < 60:
        return f"{s} s"
    h, m = divmod(s // 60, 60)
    if h and m:
        return f"{h} h {m:02d} min"
    return f"{h} h" if h else f"{m} min"


def estado_visual(a, modo, recente=False):
    """(rótulo, cor, estado) do cronômetro. Cores: pomodoro ciano, livre turquesa, pausado âmbar, intervalo roxo,
    concluída verde. `a` = sessão ativa ou None."""
    base = F["turquesa"] if modo == "livre" else F["ciano_lum"]
    if a is None:
        if recente:
            return "Sessão concluída", F["verde"], "concluida"
        return ("Estudo livre" if modo == "livre" else "Foco"), base, "parado"
    if a["estado"] == "paused":
        return "Pausado", F["ambar"], "pausado"
    if a["tipo"] != "foco":
        return ROTULO_TIPO[a["tipo"]], F["roxo"], "intervalo"
    return ("Estudando" if a["modo"] == "livre" else "Foco"), (F["turquesa"] if a["modo"] == "livre" else F["ciano_lum"]), "andamento"


def texto_ciclo(c):
    return f"Sessão {c['atual']} de {c['total']}"
