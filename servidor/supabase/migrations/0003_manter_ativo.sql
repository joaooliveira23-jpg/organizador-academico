-- Estudos em Grupo · manutenção · consulta diária para o projeto gratuito não ser pausado por inatividade
-- Aplicar depois da 0002: painel > SQL Editor > colar este arquivo inteiro > Run (uma vez).
-- A tarefa .github/workflows/manter_ativo.yml chama esta função uma vez por dia com a chave PÚBLICA.
-- Ela só devolve a hora do servidor: não lê nem grava nenhum dado.
create function public.manter_ativo() returns timestamptz
  language sql stable set search_path = '' as $$
  select now()
$$;

revoke execute on function public.manter_ativo() from public;
grant execute on function public.manter_ativo() to anon, authenticated;
