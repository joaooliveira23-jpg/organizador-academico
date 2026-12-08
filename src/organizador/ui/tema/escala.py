"""Escala tipográfica, espaçamentos e raios do app, SEM Qt (testável). Telas e componentes usam estes NOMES; números
soltos de tamanho de fonte ou de espaço não devem aparecer no código das telas."""

# tamanho de fonte (px) por papel do texto
FONTE = dict(
    numero=28,     # números grandes de indicadores
    titulo=26,     # título de cada tela (um por tela)
    indicador=24,  # números dos indicadores compactos (barra de totais, cartões da Início)
    destaque=20,   # valores em destaque menores (cronômetro do cartão, mês do calendário)
    secao=16,      # título de painel / seção / nome do dia
    corpo=14,      # texto normal, títulos de itens
    compacto=13,   # títulos em cartões estreitos (colunas da semana)
    apoio=12,      # textos secundários: disciplina, datas, contagens
    legenda=11,    # rótulos pequenos, etiquetas, cabeçalhos de grupo
)

# espaçamentos (px) em degraus
ESPACO = dict(xs=4, s=8, m=12, l=16, xl=24)

# raios de borda (px)
RAIO = dict(s=8, m=10, l=12, xl=16, pilula=999)

# peso por papel (os demais são normais)
PESO = dict(numero=700, titulo=700, indicador=700, destaque=700, secao=700)
