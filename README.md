# Organizador Acadêmico — Fase 1 (MVP)

Windows (PowerShell), dentro desta pasta:

    py -3.12 -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python iniciar.py

Testes (não precisam do PySide6; precisam do httpx):  python -m unittest discover -s tests -v

Dados: %APPDATA%\OrganizadorAcademico\ (organizador.db e backups\). Para testar sem mexer nos seus dados:
    set ORGANIZADOR_DADOS=C:\temp\teste

## Estudos em Grupo, fase 3: salas privadas, convites e membros (v32)

Decisões desta fase: salas só por convite (nada é listado publicamente) e e-mail pelo Brevo gratuito.

- **Salas**: a aba mostra os cartões das suas salas (e as arquivadas à parte). Criar sala pede nome, descrição, cor
  e ícone (os mesmos seletores das Disciplinas). Limites: 10 salas por pessoa, 50 membros por sala.
- **Convites**: o dono ou um moderador gera um código (ex.: `ABCDE-FGHJK`) com validade de 1 a 30 dias e de 1 a 50
  usos, copia e manda para os colegas. O código aparece só na hora; o servidor guarda apenas o hash. Convites podem
  ser revogados; arquivar a sala revoga todos. Entrar: botão Entrar com convite (maiúsculas e hífen não importam).
- **Dentro da sala**: abas Membros, Convites (dono e moderadores), Histórico e Denúncias (só o dono). Papéis: o dono
  promove ou rebaixa moderadores, transfere a sala e remove qualquer um; moderador convida e remove membros comuns;
  todos podem sair e denunciar. O dono só sai depois de transferir a sala (ou exclui a sala).
- **O que compartilho**: ao criar ou entrar numa sala, um diálogo pergunta item por item (tempo total, tempo por
  disciplina, tarefas concluídas, estudando agora, meta semanal, ranking); tudo começa desligado e vale por sala.
  Nesta versão as escolhas só ficam salvas; o envio dos resumos começa na fase 4 e vai respeitá-las.
- **Servidor**: migração `servidor/supabase/migrations/0002_salas.sql` (aplicar depois da 0001). Toda escrita passa
  por funções que conferem papel, limites e validade; leitura só para membros (RLS). Guia do Brevo e o local certo
  do endereço do projeto em `servidor/README.md`.
- **Correções da v31**: a aba não fica mais presa em "Conectando…" quando algo falha; biblioteca faltando agora diz
  o comando para instalar; textos dos cartões não são mais cortados em janelas largas (cartões numa coluna de
  largura máxima em Configurações e na aba); "Minha conta" virou um botão com ícone para caber na janela mínima.
- **Testes**: 23 novos no app (280 no total) (salas com servidor falso, rotas e mensagens do servidor) e testes de acesso da 0002
  com quatro usuários no PostgreSQL (`servidor/scripts/testar_sql_local.sh`).
- **Servidor sempre disponível**: consulta diária e backup semanal pelo GitHub Actions (`.github/workflows/`), com a
  migração `0003_manter_ativo.sql`; os segredos necessários estão na seção 6 de `servidor/README.md`.
- **Código**: `grupo/salas.py`, `ui/paginas/grupo_salas.py`, `ui/componentes/dialogos_grupo.py`; alterados
  `grupo/backend/*`, `contexto.py`, `ui/paginas/grupo.py`, `ui/paginas/config.py`. Banco local sem migração.

## Estudos em Grupo, fase 2: servidor, conta e perfil (v31)

Primeira parte do módulo colaborativo aprovado no documento "Estudos em Grupo — Análise de viabilidade e
planejamento". O uso individual não muda: com o módulo desligado (padrão), nada é enviado pela internet e o
programa nem carrega as bibliotecas de rede.

- **Nova aba Estudos em Grupo** (menu Colaboração, Ctrl+8; Configurações passou para Ctrl+9): ativar o módulo, criar conta (nome, e-mail e senha com
  8+ caracteres, letras e números), confirmar o e-mail, entrar, mudar o nome de exibição, sair e excluir a conta.
  Sem internet, a aba avisa e o resto do programa segue normal; o login salvo é retomado ao reabrir.
- **Configurações > Estudos em Grupo**: ligar/desligar e informar o endereço do projeto Supabase e a chave pública.
  A chave secreta (`sb_secret_...` ou `service_role`) é recusada. Configurações e a aba rolam em janelas baixas.
- **Segurança**: a senha nunca é guardada; o token de renovação fica no Cofre de Credenciais do Windows (`keyring`),
  não no SQLite. Toda chamada de rede roda numa thread separada; a janela não trava esperando o servidor.
- **Código novo** em `src/organizador/grupo/`: `config.py` (configuração, sem rede), `conta.py` (regras da conta),
  `cofre.py`, `backend/base.py` (contrato, para poder trocar de provedor), `backend/supabase.py` (HTTPS com `httpx`)
  e `backend/falso.py` (servidor em memória para testes). Telas: `ui/paginas/grupo.py` e
  `ui/componentes/segundo_plano.py`. Alterados: `contexto.py`, `janela_principal.py`, `paginas/config.py`,
  `tema/icones.py`, `requirements.txt`, `.gitignore`.
- **Banco local**: sem migração nesta versão (só chaves `grupo.*` na tabela `configuracao`).
- **Servidor** em `servidor/`: migração `0001_perfil.sql` (perfil com RLS, perfil criado no cadastro,
  `excluir_minha_conta`) e testes de acesso com dois usuários. Passo a passo em `servidor/README.md`.
- **Testes**: 36 novos (validações, conta com servidor falso, cliente HTTPS com respostas simuladas, uso fora da
  thread da conexão SQLite, módulo desligado sem importar `httpx`/`keyring`). Agora precisam de `httpx`
  (`pip install -r requirements.txt`).
- **Executável**: o PyInstaller precisa incluir `httpx` e `keyring`. Se o executável disser que não há cofre de
  credenciais, gere de novo com `--collect-all keyring`.

## Gráficos com as cores das disciplinas (v30)

- **Por disciplina**: cada barra na cor cadastrada da disciplina (buscada pelo ID; sem disciplina ou sem cor = cinza
  neutro). Nome e duração continuam nas cores de texto do tema. Clique abre o detalhe.
- **Tempo por dia**: colunas em ciano. Com o mouse (ou o foco do teclado) sobre uma coluna, só ela vira segmentos
  empilhados na cor de cada disciplina, com altura proporcional ao tempo dela no dia; a altura total, a escala e o rótulo
  não mudam. Ao lado, uma caixa com a data, o total e, por disciplina, cor, nome, duração e porcentagem. Dia com uma
  matéria: a coluna inteira na cor dela. Dia sem estudo: só "Sem estudo registrado", sem divisão nem porcentagem.
- **Cálculo**: o serviço agrupa as sessões por data e ID da disciplina (mesmas regras de contagem, com "Sem disciplina")
  e entrega a composição pronta; as proporções são calculadas em segundos e as fronteiras dos segmentos vêm da soma
  acumulada, então os segmentos fecham a coluna. O movimento do mouse só redesenha (nenhuma consulta ao banco).
  Mudar a cor de uma disciplina atualiza os dois gráficos.
- **Meta semanal** sem meta: só o título, "Sem meta" e "Definir meta", alinhados com os outros cartões (a linha da
  barra de progresso, escondida, centralizava o conteúdo do cartão).

## Estatísticas conferida com o Context7 (v29)

Consulta à documentação oficial do Qt for Python 6 pelo Context7 (`/websites/doc_qt_io_qtforpython-6`):
- Folha de estilo única aplicada uma vez no app e diferenças por seletor de propriedade, com recálculo ao mudar a
  propriedade: já seguido (`marcar()`).
- Nome acessível em widgets sem texto (desenhados e botões só com ícone): já seguido.
- Política de foco: gráficos e linhas de "Por disciplina" passaram de StrongFocus para TabFocus, a convenção do app
  (o Tab chega a eles; o clique do mouse não deixa o anel de foco).
- `QComboBox.findData` compara exatamente: os combos da aba guardam inteiros/None (a lista de períodos guarda um índice).
- Removida a regra de estilo `sublinhado`, sem uso desde a v26.
- Não adotado: a doc sugere cores pelo `palette()` e medidas em em/pt; o app inteiro usa a paleta própria em px,
  e mudar só esta aba a desalinharia das outras.

## Estatísticas padronizada com as outras abas (v28)

Auditoria da aba com a documentação oficial do Qt for Python 6 (seletores de propriedade e recálculo do estilo ao mudar
uma propriedade; `QScrollArea.widgetResizable`) e comparação com Tarefas, Minha Semana e Disciplinas:
- Medidas, cores e textos da aba agora ficam em `ui/tema/estatisticas_visual.py` (sem Qt, testado), como
  `semana_visual`, `tarefas_visual` e `disciplinas_visual`.
- Margens da página iguais às de Tarefas (24/18/24/16); setas e combos com 36 px de altura mínima, como na Minha Semana;
  botão principal com 40 px, como em Tarefas; alturas mínimas em vez de fixas.
- Números dos cartões no papel `indicador` (o mesmo de Tarefas, Início e Minha Semana).
- Histórico: lista e detalhes no painel grande (`painelG`), o mesmo da lista/detalhe da aba Disciplinas.
- Origem mostrada do mesmo jeito (texto em coluna) nos Últimos registros e no Histórico.
- Sem mudanças nas regras de dados.

## Estatísticas: visão geral sem filtro e novo Histórico (v27)

- **Visão geral** sem o filtro "Todas as disciplinas": para ver uma matéria, clique nela em Por disciplina (abre o detalhe).
  Os números da visão geral são sempre de todas as disciplinas.
- **Últimos registros de estudo**: cada linha mostra a disciplina (e, menor, a atividade), a origem e a duração.
- **Detalhe**: Tempo por atividade só com o detalhamento por atividade (saiu "Atividades recentes").
- **Histórico de estudos** no padrão da aba Disciplinas: filtros de período, disciplina e origem; faixa com o total e a
  quantidade de registros filtrados; à esquerda as sessões agrupadas por dia (mais recentes primeiro: horário,
  disciplina, atividade, origem, duração); à direita os detalhes da sessão selecionada (data, horário, origem, como a
  sessão terminou, duração, notas) e **Corrigir registro**, disponível só para lançamentos manuais. Setas para cima/baixo
  percorrem a lista; Enter ou duplo clique corrigem um lançamento manual. Em janelas estreitas os detalhes vão para baixo.

## Ajustes da aba Estatísticas (v26)

Visão geral
- **Produtividade** substitui Dias estudados: tempo total de TODAS as disciplinas (ignora o filtro de disciplina) contra o
  período anterior, no padrão do cartão Diferença: "+1h 20min", aumento/redução/estável, percentual e o total de referência.
  Com o período em andamento, compara os mesmos dias decorridos ("mesmos dias"). A média por dia passou para o cartão
  Tempo estudado.
- **Últimos registros de estudo** substitui a faixa "Registros do período": as 5 sessões mais recentes do período e do
  filtro, com data/hora, atividade, disciplina, origem e duração. "Ver histórico" continua no cabeçalho do painel.

Detalhe da disciplina
- Saiu o cartão Tarefas planejadas concluídas (e a frase correspondente). O cálculo continua no serviço, sem uso na tela.
- **Tempo por atividade** abre por padrão e mostra, abaixo dos grupos, as atividades recentes da disciplina. Saiu o
  "Ver histórico" do detalhe (o histórico abre pela visão geral).
- Seletores **Período atual** e **Comparar com**: a semana em curso aparece como "Semana atual" (o mês, "Mês atual") e
  pode ser escolhida também como comparação; as demais, pelas datas ("23–29 nov 2026").

## Estatísticas no layout aprovado (v25)

A aba segue as ilustrações aprovadas; as regras de dados da v24 não mudaram.
- **Visão geral**: setas + datas ("23–29 nov 2026") | Semana/Mês/Intervalo | **Todas as disciplinas** (o filtro vale para
  tudo: total, dias, gráficos e histórico, então as somas continuam batendo). Cartões Tempo estudado (com "1h 20min a mais
  que na semana anterior", mesma regra de corte do detalhe), Meta semanal (só na semana; opcional) e Dias estudados.
  Barras com o valor escrito; Por disciplina em ciano, com a disciplina filtrada em destaque; faixa "Registros de …  Ver histórico".
- **Detalhe**: trilha "Estatísticas" para voltar; Período atual / Comparar com (listas com as datas completas, a
  sugestão marcada e "Escolher datas…") / tipo. Cartões Tempo estudado, Diferença (aumento, redução ou estável) e
  Tarefas planejadas. Gráfico com alternador Total por período | Ritmo acumulado; no ritmo, a série atual é cheia, a
  referência tracejada e cada uma tem o nome e o total numa pílula junto à linha. "Comparação até sexta-feira" no
  subtítulo quando a semana está em andamento. Tempo por atividade recolhível e "Ver histórico".
- **Histórico**: trilha de volta para a vista de origem; mesmos seletores; filtros de disciplina e de origem.
- Tempo no formato das ilustrações: "6h 40min", "45min", "1h". Cartões quebram em linhas na janela mínima (900×600).

## Aba Estatísticas (v24)

Menu: Produtividade → Estatísticas (Ctrl+7; Configurações passou para Ctrl+8). Três vistas: **Visão geral**,
**Detalhe da disciplina** e **Histórico de estudos**. "Voltar" (Alt + seta para a esquerda) restaura a vista anterior com
o período, os filtros e o modo do gráfico que estavam em uso (na v25, pela trilha no topo). Ctrl+N = Registrar estudo.

Regras (todas em `servicos/estatisticas_servico.py`, testáveis sem Qt; a tela só desenha):
- **Fonte**: o histórico do Foco (`sessao_foco`), com a mesma regra do FocoServico (`VALIDO`): entram Pomodoro, cronômetro
  livre, sessões encerradas antes do fim e registros manuais; ficam fora pausas, canceladas/descartadas e sessões em
  andamento ou pausadas. Tempo somado em segundos.
- **Disciplina**: a ATUAL da tarefa (trocar a matéria da tarefa leva o tempo junto); tarefa apagada de vez usa a disciplina
  e o título gravados na sessão; sem vínculo = "Sem disciplina". Disciplinas arquivadas continuam nas estatísticas.
- **Consistência**: total, gráficos, tempo por atividade e histórico usam o mesmo filtro e o mesmo conjunto de registros.
  A paginação do histórico (100 por vez) só limita a lista; os totais vêm de uma soma à parte.
- **Dias estudados** = datas distintas com tempo > 0. Registros, sessões Pomodoro concluídas e tarefas concluídas são
  medidas separadas (faixa no rodapé da visão geral).
- **Períodos**: Semana (segunda a domingo), Mês e Intervalo, inclusivos, no calendário local. A aba abre na semana atual.
- **Comparação** (detalhe): sugere a semana/o mês anterior ou o intervalo anterior de mesma duração; dá para escolher outro.
  Período em andamento: os dois lados usam o mesmo número de dias decorridos (corte marcado no gráfico; dias futuros sem
  ponto). Períodos completos de durações diferentes: a tela informa os dias de cada um e a média por dia de calendário.
  Diferença absoluta e percentual sobre a referência; referência zero = só a diferença em tempo.
- **Rótulos**: Semana atual, Semana anterior, ou as datas (16–22 nov; com o ano quando não é o corrente).
- **Tarefas planejadas concluídas** (detalhe): tarefas principais da disciplina com prazo no trecho analisado, sem
  canceladas e sem lixeira; concluída = conclusão registrada até o fim do trecho. É um recálculo com os dados ATUAIS.
- **Tempo por atividade**: categorias das tarefas, Estudo direto (na disciplina, sem tarefa), Sem categoria e Tarefas
  excluídas (título gravado); cada grupo abre a lista de tarefas com tempo e participação.
- **Registrar estudo** usa o diálogo manual de sempre (no detalhe, já com a disciplina, se ela não estiver arquivada).
  **Corrigir** (histórico, duplo clique ou Enter) altera o próprio registro manual, com as mesmas validações; sessões
  cronometradas não são editáveis.
- **Meta semanal** (opcional, em horas, link na visão geral da semana): independente da meta diária de sessões do Foco.

Também nesta versão: `FocoServico.atualizar_manual()`; removida uma 2ª definição antiga de `FocoServico.por_disciplina`
(sem chamadas) que usava o nome gravado da disciplina; o diálogo manual agora pré-seleciona de fato o alvo pedido
(`findData` não compara tuplas no PySide6), mostra a data como dd/mm/aaaa e os botões em português; o campo Notas
ganhou o estilo do tema.

## Organização da interface (v23)

Auditoria com a documentação do Qt 6 aplicada sem mudar a identidade visual:

- **Escala nomeada** (`ui/tema/escala.py`): 9 papéis de texto (`numero` 28, `titulo` 26, `indicador` 24, `destaque` 20, `secao` 16, `corpo` 14, `compacto` 13, `apoio` 12, `legenda` 11), espaçamentos e raios. Nada de tamanhos soltos em px nas telas.
- **Folha de estilo única** (`ui/tema/estilo.py`), aplicada uma vez em `app.py` antes da primeira janela. As telas não montam mais estilo em texto (`setStyleSheet` em widgets: 122 → 0); usam propriedades lidas pela folha: `papel`, `tom`, `peso`, `variante`, `sup`. Para mudar uma propriedade depois de exibido, use `marcar(w, ...)` (refaz o polish).
- **Componentes únicos** (`ui/componentes/base.py`): `texto()`, `Pilula`, `QuadroIcone`, `CartaoCor` e `CabecalhoTela` (ícone + título + subtítulo + ações) em todas as telas. Cores que vêm dos dados (disciplina, categoria, prioridade) são pintadas pelo componente, não por CSS por widget.
- **Teclado e acessibilidade**: `Ctrl+1…7` trocam de tela (na ordem do menu), `Ctrl+F` vai para a busca da tela, `Ctrl+N` cria tarefa (ou evento, no Calendário). Cartões clicáveis entram no Tab e abrem com Espaço/Enter (em Tarefas, Espaço seleciona e Enter edita). Botões só recebem foco pelo Tab (clique do mouse não deixa realce preso) e botões só com ícone têm nome para leitor de tela (`ui/componentes/acessibilidade.py`).
- **Hierarquia dos cartões**: uma regra só (`tarefas_visual.etiqueta_status`) — "A fazer" no prazo não leva etiqueta; atrasada sempre em vermelho, hoje em âmbar. Em Disciplinas, "Adicionar tarefa" virou ação secundária: a principal da tela é "Nova disciplina".
- Slots marcados com `@Slot(...)`; cliques conferem o botão do mouse.
- `semana.py`, `tarefas.py` e `cadastros.py` foram divididos em três arquivos cada: `*_componentes.py` (peças visuais), `*_montagem.py` (construção dos layouts) e o arquivo da página (dados e ações). A divisão foi conferida pixel a pixel: telas idênticas.

## Minha Semana sem o Foco Integrado (v22)

- A linha do Foco Integrado saiu da Minha Semana: o foco é controlado só na aba Foco (um único timer, `FocoServico`). As colunas dos dias ficam com a altura que ela ocupava.
- No menu ⋮ de cada cartão: **Estudar no Foco** (escolhe a tarefa e abre a aba Foco) e **Iniciar foco agora** (escolhe, inicia e abre a aba Foco). Quando uma sessão termina com a Minha Semana aberta, a pergunta sobre concluir a tarefa continua aparecendo ali.
- Itens de "Atividades que precisam de atenção" e "Próximos prazos" agora têm título e detalhe em uma linha cada (cortam com "…", texto completo no tooltip): com quebra de linha eles se sobrepunham quando o painel tinha 3 itens.
- Removidos de `semana_visual.py` os limites que só existiam para o Foco Integrado (`foco_compacto`, `foco_so_icones`).

## Ícones Phosphor (v21)

- Todos os ícones da interface são da família **Phosphor** (licença MIT, `ui/icones/LICENSE-Phosphor.txt`), peso regular; `-fill` só onde o ícone precisa de massa (play, seleção). Os SVGs ficam em `ui/icones/` (68 arquivos, funcionam offline) e nada novo precisa ser instalado: o QtSvg já vem no PySide6.
- O mapa "função → ícone" é um só: `ui/tema/icones.py` (sem Qt). Telas pedem ícones por chave (`"lixeira"`, `"prazo"`, `"iniciar"`...), nunca pelo arquivo; tipos do Calendário, status das tarefas e ícones de disciplina/categoria também saem dali (as chaves gravadas no banco — `livro`, `calculadora`... — não mudaram).
- `ui/componentes/icones.py` pinta o SVG na cor da paleta (`pixmap`, `qicone`, `com_icone`, `RotuloIcone`, `quadro`, `icone_texto`), com cache e nitidez em telas com escala.
- Os caracteres usados antes como ícone (▤ ◷ ⚙ ✔ ⋮ ...) saíram; `tests/test_icones.py` garante que não voltem e que todo ícone mapeado exista na pasta.
- Para gerar executável (PyInstaller), inclua a pasta: `--add-data "src/organizador/ui/icones;organizador/ui/icones"`.

## Revisão de interface (v20)

- Paleta única em `ui/tema/paleta.py` (sem Qt): fundo, superfícies, texto, borda, destaque, prioridade e status. As paletas das telas (`C`, `S`, `F`, `CAL`) só dão nomes locais a esses valores; cores de disciplina e de categoria de evento continuam sendo dados. Testes em `tests/test_paleta.py` (inclui contraste mínimo do texto).
- Nada mais alarga a janela: `ui/componentes/texto.py` traz `RotuloElidido`/`BotaoElidido` (uma linha, corta com "…", texto completo no tooltip; `text()` devolve o texto inteiro) e `TextoLimitado` (até N linhas). O `FlowLayout` saiu do Calendário para `ui/componentes/fluxo.py` (opção `encolher=True` para etiquetas) e não deixa mais o último item vazar pela borda.
- Início: títulos e disciplinas cortam com "…"; abaixo de 880 px de conteúdo a coluna da direita desce e os atalhos do topo somem; cartão "Acesso rápido" removido (repetia o topo e o menu).
- Minha Semana: as 7 colunas cabem até na janela mínima (900 px); cartões com título em até 3 linhas, menu ⋮ no canto e etiquetas que quebram linha; indicador só com o gráfico em janelas estreitas.
- Foco: prazo na segunda linha do cartão (não é mais cortado). Configurações redesenhada (cartões Backup e Local dos dados, com a data do último backup). Menu: módulos "em breve" ocultos (`MOSTRAR_EM_BREVE` em `janela_principal.py`) e item "Backup" duplicado removido. Barras de rolagem horizontais estilizadas.
- Tarefas: na ordem padrão (prazo) as concluídas/canceladas vão para o fim.

## Aba Disciplinas / Categorias (v19)

- Esquerda (~35%): lista de disciplinas com busca (nome, código, professor, semestre — só campos reais), filtro Ativas/Arquivadas/Todas e cartões horizontais (barra na cor da disciplina, ícone, nome, "semestre · código", pílula "N tarefas"). Direita (~65%): identificação, Professor/Semestre/Cor, Descrição, Progresso das tarefas, Categorias relacionadas e Ações. Clicar num cartão só troca o detalhe.
- Progresso é sempre calculado na hora das tarefas reais (fora da lixeira; só tarefas principais): concluídas, pendentes e atrasadas (subconjunto das pendentes). O percentual é concluídas ÷ (concluídas + pendentes); canceladas não contam. Sem tarefas aparece "Esta disciplina ainda não possui tarefas." (nunca divide por zero). Nada disso é gravado.
- Arquivar só marca `arquivada`: tarefas, eventos e sessões ficam como estão; a disciplina deixa de ser oferecida em novas tarefas/eventos/estudos (Tarefas, Calendário e Foco continuam resolvendo o histórico). Com pendentes, pede confirmação. Remover: sem vínculos pede confirmação; com vínculos (tarefas, lixeira, eventos, sessões) avisa, recomenda arquivar e só remove com "Remover e desvincular" — nunca apaga tarefas/eventos/sessões (as sessões mantêm o nome gravado).
- Categorias de TAREFA (`categoria`) são distintas dos tipos do Calendário (`categoria_evento`): nada é unificado. "Gerenciar categorias" cria/edita (nome, cor, ícone, descrição)/remove; remover uma categoria nunca apaga tarefas. Clicar numa categoria relacionada abre Tarefas filtrada por disciplina + categoria (chip removível).
- Migração `008_disciplina_campos.sql` (backup `.pre-v7.bak` automático): colunas opcionais `codigo`/`icone` em `disciplina` e `descricao`/`icone` em `categoria`. Dados existentes não mudam.
- Regras sem Qt: `ui/tema/disciplinas_visual.py` (testes em `tests/test_disciplinas_visual.py`); serviço: `servicos/cadastro_servico.py` (`tests/test_disciplinas.py`). `CadastroServico.base_estatisticas()` deixa os dados prontos para a futura aba Estatísticas, que ainda não existe — por isso não há botão "Ver estatísticas".

## Aba Tarefas — cartões horizontais (v18)

- Cabeçalho com painel único de indicadores (Total, Concluídas, Pendentes, Atrasadas — calculados das tarefas reais fora da lixeira; atrasadas são um subconjunto das pendentes) e o único botão "+ Nova tarefa".
- Filtros rápidos (Todas / Pendentes / Concluídas / Atrasadas, com contagem) + pesquisa (título, descrição e disciplina, sem acento) + disciplina, prioridade e status detalhado. Rápido e status detalhado nunca se contradizem: escolher um zera o outro. Ordenação e Lixeira ficam num menu e num botão discretos. O modo grade não foi implementado, então seu botão não existe.
- Cada tarefa é um cartão (barra na cor da disciplina, ícone da categoria, nome/disciplina, prazo + relativo calculado na hora, prioridade, status, menu ⋮). Clique seleciona, Ctrl soma, Shift seleciona intervalo, duplo clique edita; selecionar nunca altera a tarefa. A barra inferior atua sobre a seleção (Editar só com uma). Os cartões são as MESMAS linhas de `tarefa` usadas por Minha Semana, Calendário e Foco.
- Regras e formatações sem Qt em `ui/tema/tarefas_visual.py` (testadas em `tests/test_tarefas_visual.py`). Até 150 cartões são criados por vez ("Mostrar mais" carrega o resto).

## Aba Minha Semana — layout adaptativo (v17)

- Regiões: cabeçalho (título, indicador verde de conclusão, "+ Nova tarefa"), barra de navegação (semana anterior/próxima/"Esta semana" + filtros de **disciplina** e **prioridade**), sete colunas (o Foco Integrado saiu na v22), painéis "Atividades que precisam de atenção" (60%) e "Próximos prazos" (40%), e a seção recolhível "Pendências de semanas anteriores".
- As regras de tamanho ficam em `ui/tema/semana_visual.py` (sem Qt, testadas em `tests/test_semana_visual.py`) e usam a largura/altura **da área de conteúdo** (janela menos o menu). Abaixo de 1000 px os painéis empilham e os filtros descem para uma segunda linha; colunas estreitas (<118 px) abreviam o dia (Seg, Ter…). A largura mínima de coluna é 86 px (v20), então os sete dias cabem até na janela mínima.
- Altura: só o planejamento estica; os demais blocos nunca ficam menores que o próprio tamanho (sem cartões esmagados). Cada dia rola a lista de tarefas internamente (cabeçalho e "+ Adicionar" fixos). A página só rola na vertical quando o conteúdo não cabe.
- Os filtros escondem itens nas colunas, em "atenção", "próximos prazos" e "pendências"; o indicador de progresso continua sendo o da semana inteira. Nenhuma regra de negócio ou dado foi alterado.

## Aba Foco — ferramenta de controle do tempo (v16)

- A aba Foco é só **controle de tempo**: não mostra histórico, gráficos nem indicadores de produtividade. Os dados e consultas continuam em `FocoServico` (`resumo`, `historico`, `tempo_por_tarefa_lista`, `tempo_por_disciplina`, `acumulados`…) para a futura aba Estatísticas.
- **Duas telas, um só estado** (`FocoServico`): *preparação* (modo, cronômetro circular, controles, cartão do alvo, painel de seleção, registro manual) e *imersiva* (só o anel, os botões e a saída discreta). Iniciar uma sessão abre a imersiva e esconde o menu lateral; **Esc** ou "Sair do modo imersivo" volta **sem parar** a sessão; o botão de modo imersivo reabre a imersiva. Finalizar/descartar/terminar volta à preparação.
- **Modos**: *Pomodoro* (regressivo, anel com o progresso real, ciclo "Sessão N de M") e *Cronômetro livre* (00:00:00 progressivo, sem duração; o anel só gira para indicar que corre — sem % falso). O modo só muda sem sessão ativa.
- **Alvo**: uma tarefa real **ou** uma disciplina (estudo direto: o tempo vai para a disciplina; nenhuma tarefa é criada). Não dá para trocar durante a sessão.
- **Contagem**: só tempo real estudado. Pausas e intervalos nunca entram. "Sessão atual" mostra o tempo estudado; a duração planejada aparece à parte. Finalizar antes do fim pede **Salvar tempo / Descartar / Voltar** (descartar pede confirmação; menos de 1 minuto só pode ser descartado). Concluir uma sessão nunca conclui a tarefa.
- **Registro manual**: tarefa ou disciplina, data (não futura), início/término opcionais (a duração é calculada) ou duração, notas. Fica no mesmo histórico (`origem = manual`); conta tempo, não conta como sessão nem como "interrompida".
- Banco: migração `007_foco_modos.sql` (modo, origem, alvo, observações, tempo de pausa; duração planejada 0 = sem duração).

## Aba Foco — como o tempo é contado

- O cronômetro usa horários gravados no banco (não decrementos): trocar de aba não interrompe, e se o programa for fechado a sessão volta **pausada**, contando só até o último sinal de vida (o tempo com o programa fechado nunca é somado).
- Entram nos totais as sessões **concluídas** (tempo planejado cumprido) e **interrompidas** (finalizadas antes do fim, com pelo menos 1 minuto; contam tempo, mas não como sessão completa). **Canceladas** e **pausas** nunca entram.
- A disciplina de um tempo é a **atual** da tarefa (corrigir a disciplina da tarefa move o tempo já estudado); o registro original da sessão (título, disciplina e horários) nunca é alterado e o histórico continua mesmo se a tarefa for excluída.
- Concluir uma sessão **não** conclui a tarefa: o programa pergunta.
- As configurações (engrenagem ⚙ no cronômetro) valem para as próximas sessões.

## Aba Calendário — visual

- Células desenhadas (sete colunas iguais, sem largura mínima: nunca há rolagem horizontal; 4, 5 ou 6 semanas conforme o mês). Etiquetas coloridas por categoria vêm dos dados reais (tarefas e eventos); o que não cabe vira "+N outros itens".
- Cores das categorias: `src/organizador/ui/tema/calendario_visual.py` (só interface; o banco não muda).
- Filtros e legenda quebram de linha; abaixo de ~1180 px os filtros usam nomes curtos (nome completo no tooltip).
- ⌄ abre o seletor de mês/ano; ⌕ ativa a pesquisa (nome, local, disciplina); clicar num dia abre o resumo flutuante.

## Tipo (categoria) das tarefas

Cada tarefa tem um **tipo** do Calendário (Tarefa, Provas e avaliações, Entregas...), independente da *origem* (tarefa x evento). Edite no formulário da tarefa ("Tipo (Calendário)") ou no Calendário: botão direito na etiqueta → "Alterar categoria" (também em Detalhes e no resumo do dia). Tarefas antigas ficam como "Tarefa"; nada é classificado automaticamente.
