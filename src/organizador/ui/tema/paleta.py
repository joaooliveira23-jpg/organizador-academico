"""Paleta ÚNICA do app, SEM Qt (testável). Todas as telas tiram daqui as cores de fundo, texto, borda, destaque e estado.
As paletas por tela (S da Semana, F do Foco, CAL do Calendário e C do tema geral) apenas dão nomes locais a estes valores;
cores que são DADO (disciplina, categoria de evento) continuam vindo do banco ou do próprio módulo da tela."""

P = dict(
    # superfícies, da mais funda para a mais elevada
    fundo="#0B1422", lateral="#0E1929", painel="#111E2E", cartao="#152335", controle="#182638", hover="#1C2D42",
    borda="#26384D",
    # texto (contraste sobre `painel`: tx 15,3:1 · tx2 6,6:1 · tx3 3,5:1, este só para texto auxiliar/desabilitado)
    tx="#F1F5F9", tx2="#94A3B8", tx3="#64748B",
    # destaque e estados
    acao="#22BDF2", acao_hover="#7DD3FC", sobre_acao="#04121C", hoje="#22D3EE",
    ok="#22C55E", perigo="#F87171", alerta="#FBBF24", ambar="#F59E0B", roxo="#A879FF",
    # série de referência nos gráficos de comparação (período anterior): azul-acinzentado, sempre ao lado do ciano
    referencia="#8EA6C9",
)

# prioridade e status: os mesmos em todas as telas
COR_PRIO = {"alta": P["perigo"], "media": P["alerta"], "baixa": P["ok"]}
COR_STATUS = {"a_fazer": P["tx2"], "em_andamento": P["acao"], "concluida": P["ok"], "cancelada": P["tx3"]}
