from organizador.ui.tema.paleta import P

# nomes antigos (usados nas telas Início/Configurações, diálogos e menu) apontando para a paleta única
C = dict(bg=P["fundo"], lat=P["lateral"], sf=P["painel"], sec=P["controle"], bd=P["borda"], tx=P["tx"], mut=P["tx2"],
         azul=P["acao"], verde=P["ok"], roxo=P["roxo"], amar=P["alerta"], verm=P["perigo"],
         alerta="#EF4444", ambar=P["ambar"], lavanda="#A78BFA", violeta="#8B5CF6")
C["ac"], C["bad"] = C["azul"], C["verm"]

# folha de estilo única do app (gerada em tema/estilo.py a partir da paleta e da escala); aplicada uma vez em app.py
from organizador.ui.tema.estilo import FOLHA as QSS  # noqa: E402,F401


def mix(base, cor, t):
    """Mistura duas cores hex (t = parcela de `cor`): fundo escuro com leve tonalidade."""
    a = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(cor[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x * (1 - t) + y * t) for x, y in zip(a, b))
