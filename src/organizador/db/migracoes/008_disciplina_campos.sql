-- Disciplinas e categorias: só campos que faltavam. IDs, nomes, cores e vínculos existentes ficam intactos.
-- `codigo` e `icone` (opcionais) em disciplina; `descricao` e `icone` (opcionais) em categoria. O semestre continua em
-- `periodo_letivo`; "arquivada" já existia. Nenhum dado é criado ou alterado: as colunas novas nascem vazias (NULL).
ALTER TABLE disciplina ADD COLUMN codigo TEXT;
ALTER TABLE disciplina ADD COLUMN icone TEXT;
ALTER TABLE categoria ADD COLUMN descricao TEXT;
ALTER TABLE categoria ADD COLUMN icone TEXT;
