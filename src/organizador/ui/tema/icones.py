"""Mapa ÚNICO de ícones do app, SEM Qt (testável): função na interface -> arquivo do Phosphor em `ui/icones/`.
Todos os ícones são da família Phosphor (MIT, https://phosphoricons.com), peso "regular"; os que terminam em "-fill"
são do peso "fill" (usados só onde o ícone precisa de massa: play, marcador de seleção, status concluído).
Telas e componentes pedem ícones por estas CHAVES, nunca pelo nome do arquivo, para que trocar um desenho seja
mudar uma linha aqui."""

ICONE = {
    # menu e cabeçalhos das telas
    "inicio": "house", "tarefas": "check-square", "semana": "kanban", "calendario": "calendar-blank",
    "disciplinas": "books", "foco": "timer", "config": "gear-six",
    "rotina": "arrows-clockwise", "projetos": "folders", "metas": "target", "estatisticas": "chart-bar",
    "notas": "note-pencil",
    # ações
    "novo": "plus", "editar": "pencil-simple", "concluir": "check", "adiar": "clock-clockwise", "duplicar": "copy",
    "lixeira": "trash", "restaurar": "arrow-counter-clockwise", "ordenar": "arrows-down-up", "buscar": "magnifying-glass",
    "mais": "dots-three-vertical", "fechar": "x", "abrir_fora": "arrow-square-out", "expandir": "caret-down",
    "recolher": "caret-up", "avancar": "caret-right", "voltar": "caret-left", "lista": "list", "imersivo": "corners-out",
    "iniciar": "play-fill", "pausar": "pause", "encerrar": "stop", "cancelar": "x", "pular": "skip-forward",
    "pausa_cafe": "coffee", "backup": "cloud-arrow-up", "pasta": "folder-open", "arquivar": "archive",
    # informação
    "hora": "clock", "prazo": "calendar-blank", "prioridade": "flag", "atrasada": "warning", "atencao": "warning",
    "pendentes": "clock", "concluidas": "check-circle", "todas": "list-bullets", "total": "list-checks",
    "anteriores": "clock-counter-clockwise", "alvo_foco": "target", "professor": "chalkboard-teacher",
    "semestre": "calendar-blank", "categoria": "tag", "vazio_tarefas": "list-checks", "vazio_dia": "calendar-blank",
    "selecionado": "check-circle-fill", "nao_selecionado": "circle",
    # estatísticas
    "historico": "clock-counter-clockwise", "grafico_total": "chart-bar", "grafico_ritmo": "chart-line",
    "aumento": "trend-up", "reducao": "trend-down", "estavel": "equals", "voltar_vista": "arrow-left", "info": "info",
    "periodo": "calendar-dots", "meta": "target",
    # estudos em grupo
    "grupo": "users-three",
}

# status da tarefa (mesmos ícones em Tarefas, Semana e Início)
ICONE_STATUS = {"a_fazer": "circle", "em_andamento": "circle-half", "concluida": "check-circle", "cancelada": "x-circle"}

# tipo do item no Calendário/Tarefas: 'tarefa' + chaves de categoria_evento
ICONE_TIPO = {"tarefa": "check-square", "prova": "exam", "entrega": "file-arrow-up", "academico": "graduation-cap",
              "reuniao": "users-three", "aula": "chalkboard-simple", "pessoal": "heart", "feriado": "flag",
              "outro": "dot-outline"}

# ícones escolhíveis para disciplina/categoria: chave gravada no banco -> arquivo Phosphor
ICONE_CADASTRO = {"livro": "book-open-text", "calculadora": "calculator", "computador": "desktop", "codigo": "code",
                  "grafico": "chart-pie-slice", "camadas": "stack", "formatura": "graduation-cap", "documento": "file-text",
                  "ciencia": "atom", "engenharia": "gear", "etiqueta": "tag", "estrela": "star", "relogio": "clock"}


def arquivos():
    """Todos os arquivos Phosphor que o app usa (para conferir que a pasta `ui/icones/` está completa)."""
    return sorted(set(ICONE.values()) | set(ICONE_STATUS.values()) | set(ICONE_TIPO.values()) | set(ICONE_CADASTRO.values()))
