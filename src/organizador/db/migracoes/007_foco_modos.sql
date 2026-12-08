-- Foco: modo (pomodoro/livre), origem (cronômetro/manual), alvo (tarefa/disciplina), observações e tempo de pausa.
-- Recria a tabela porque o CHECK antigo (duração planejada > 0) impede o cronômetro livre (planejada 0). Dados preservados.
CREATE TABLE sessao_foco_nova (
  id INTEGER PRIMARY KEY,
  tarefa_id INTEGER REFERENCES tarefa(id) ON DELETE SET NULL,
  tarefa_titulo TEXT NOT NULL,
  disciplina_id INTEGER REFERENCES disciplina(id) ON DELETE SET NULL,
  disciplina_nome TEXT,
  tipo TEXT NOT NULL DEFAULT 'foco' CHECK (tipo IN ('foco','pausa_curta','pausa_longa')),
  estado TEXT NOT NULL CHECK (estado IN ('running','paused','completed','cancelled')),
  data TEXT NOT NULL,
  inicio TEXT NOT NULL,
  fim TEXT,
  duracao_planejada_s INTEGER NOT NULL DEFAULT 0 CHECK (duracao_planejada_s >= 0),  -- 0 = sem duração definida (livre)
  tempo_focado_s INTEGER NOT NULL DEFAULT 0,
  concluida_naturalmente INTEGER NOT NULL DEFAULT 0,
  retomado_em TEXT,
  ultimo_sinal TEXT,
  modo TEXT NOT NULL DEFAULT 'pomodoro' CHECK (modo IN ('pomodoro','livre','manual')),
  origem TEXT NOT NULL DEFAULT 'cronometro' CHECK (origem IN ('cronometro','manual')),
  alvo TEXT NOT NULL DEFAULT 'tarefa' CHECK (alvo IN ('tarefa','disciplina')),
  observacoes TEXT,
  tempo_pausa_s INTEGER NOT NULL DEFAULT 0,
  pausado_em TEXT);
INSERT INTO sessao_foco_nova(id, tarefa_id, tarefa_titulo, disciplina_id, disciplina_nome, tipo, estado, data, inicio, fim,
    duracao_planejada_s, tempo_focado_s, concluida_naturalmente, retomado_em, ultimo_sinal)
  SELECT id, tarefa_id, tarefa_titulo, disciplina_id, disciplina_nome, tipo, estado, data, inicio, fim,
    duracao_planejada_s, tempo_focado_s, concluida_naturalmente, retomado_em, ultimo_sinal FROM sessao_foco;
DROP TABLE sessao_foco;
ALTER TABLE sessao_foco_nova RENAME TO sessao_foco;
CREATE INDEX ix_sessao_data ON sessao_foco(data);
CREATE INDEX ix_sessao_tarefa ON sessao_foco(tarefa_id);
CREATE UNIQUE INDEX ux_sessao_ativa ON sessao_foco((1)) WHERE estado IN ('running','paused');
