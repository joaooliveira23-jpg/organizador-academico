CREATE TABLE categoria (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL UNIQUE, cor TEXT NOT NULL DEFAULT '#3FA7B5');
CREATE TABLE disciplina (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL UNIQUE, professor TEXT, descricao TEXT,
  cor TEXT NOT NULL DEFAULT '#3FA7B5', periodo_letivo TEXT, arquivada INTEGER NOT NULL DEFAULT 0);
CREATE TABLE tarefa (
  id INTEGER PRIMARY KEY,
  titulo TEXT NOT NULL, descricao TEXT, observacoes TEXT,
  criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  atualizado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  prazo TEXT,
  prioridade TEXT NOT NULL DEFAULT 'media' CHECK (prioridade IN ('alta','media','baixa')),
  status TEXT NOT NULL DEFAULT 'a_fazer' CHECK (status IN ('a_fazer','em_andamento','concluida','cancelada')),
  categoria_id INTEGER REFERENCES categoria(id) ON DELETE SET NULL,
  disciplina_id INTEGER REFERENCES disciplina(id) ON DELETE SET NULL,
  tarefa_pai_id INTEGER REFERENCES tarefa(id) ON DELETE CASCADE,
  tempo_estimado_min INTEGER, concluida_em TEXT, deleted_at TEXT);
CREATE INDEX ix_tarefa_prazo ON tarefa(prazo);
CREATE INDEX ix_tarefa_status ON tarefa(status);
CREATE TABLE configuracao (chave TEXT PRIMARY KEY, valor TEXT);
