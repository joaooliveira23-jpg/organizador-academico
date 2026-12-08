ALTER TABLE tarefa ADD COLUMN status_desde TEXT;
ALTER TABLE tarefa ADD COLUMN prazo_original TEXT;
UPDATE tarefa SET status_desde = COALESCE(atualizado_em, criado_em);
