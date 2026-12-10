-- Testes da migração 0003: o visitante sem login chama manter_ativo(), e só isso.
\set ON_ERROR_STOP on
set role anon;
do $$ begin
  assert public.manter_ativo() is not null, 'manter_ativo não respondeu';
  begin perform public.minhas_salas(); raise exception 'anon chamou outra função';
  exception when insufficient_privilege then null; end;
  begin perform * from public.perfil; raise exception 'anon leu perfil';
  exception when insufficient_privilege then null; end;
end $$;
reset role;
select 'OK: todos os testes da 0003 passaram' as resultado;
