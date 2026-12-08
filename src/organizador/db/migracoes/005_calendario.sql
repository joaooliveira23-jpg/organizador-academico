-- Categorias de evento: dados estruturados (a cor/nome não ficam espalhados pela interface).
-- São as categorias fixas do sistema; novas categorias podem ser inseridas aqui no futuro.
CREATE TABLE categoria_evento (
  id INTEGER PRIMARY KEY, chave TEXT NOT NULL UNIQUE, nome TEXT NOT NULL, cor TEXT NOT NULL, ordem INTEGER NOT NULL);
INSERT INTO categoria_evento(chave, nome, cor, ordem) VALUES
  ('prova',     'Provas e avaliações',       '#FF5F79', 1),
  ('entrega',   'Entregas e trabalhos',      '#FFB547', 2),
  ('academico', 'Eventos acadêmicos',        '#A879FF', 3),
  ('reuniao',   'Reuniões',                  '#27B7F3', 4),
  ('aula',      'Aulas e atividades extras', '#22C55E', 5),
  ('pessoal',   'Eventos pessoais',          '#9AA9BF', 6),
  ('feriado',   'Feriados',                  '#F59E0B', 7),
  ('outro',     'Outros',                    '#6B7280', 8);
-- Eventos criados direto no Calendário. As TAREFAS não são copiadas para cá: o Calendário lê a tabela `tarefa`.
CREATE TABLE evento (
  id INTEGER PRIMARY KEY,
  titulo TEXT NOT NULL,
  descricao TEXT,
  categoria TEXT NOT NULL DEFAULT 'outro' REFERENCES categoria_evento(chave),
  data TEXT NOT NULL,              -- AAAA-MM-DD
  hora_inicio TEXT,                -- HH:MM (opcional)
  hora_fim TEXT,                   -- HH:MM (opcional)
  disciplina_id INTEGER REFERENCES disciplina(id) ON DELETE SET NULL,
  local TEXT,
  criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  atualizado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE INDEX ix_evento_data ON evento(data);
CREATE INDEX ix_evento_disciplina ON evento(disciplina_id);
