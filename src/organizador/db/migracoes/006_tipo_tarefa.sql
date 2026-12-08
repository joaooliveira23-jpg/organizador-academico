-- Tipo (categoria do Calendário) da tarefa: separado da ORIGEM (tarefa x evento). 'tarefa' = comum, ou uma chave de
-- categoria_evento (prova, entrega...). Tarefas antigas ficam 'tarefa': nenhuma classificação automática.
ALTER TABLE tarefa ADD COLUMN tipo TEXT NOT NULL DEFAULT 'tarefa';
