CREATE TABLE sessao_foco (
  id INTEGER PRIMARY KEY,
  tarefa_id INTEGER REFERENCES tarefa(id) ON DELETE SET NULL,
  tarefa_titulo TEXT NOT NULL,                 -- cópia do título: o histórico não depende da tarefa
  disciplina_id INTEGER REFERENCES disciplina(id) ON DELETE SET NULL,
  disciplina_nome TEXT,
  tipo TEXT NOT NULL DEFAULT 'foco' CHECK (tipo IN ('foco','pausa_curta','pausa_longa')),
  estado TEXT NOT NULL CHECK (estado IN ('running','paused','completed','cancelled')),
  data TEXT NOT NULL,                          -- data local do início (AAAA-MM-DD)
  inicio TEXT NOT NULL,
  fim TEXT,
  duracao_planejada_s INTEGER NOT NULL CHECK (duracao_planejada_s > 0),
  tempo_focado_s INTEGER NOT NULL DEFAULT 0,   -- tempo acumulado até a última pausa
  concluida_naturalmente INTEGER NOT NULL DEFAULT 0,  -- 1 = o tempo planejado terminou
  retomado_em TEXT,                            -- início do trecho em execução (NULL se pausada)
  ultimo_sinal TEXT);                          -- "sinal de vida" usado na recuperação
CREATE INDEX ix_sessao_data ON sessao_foco(data);
CREATE INDEX ix_sessao_tarefa ON sessao_foco(tarefa_id);
CREATE UNIQUE INDEX ux_sessao_ativa ON sessao_foco((1)) WHERE estado IN ('running','paused');
