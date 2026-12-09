-- Testes de acesso da migração 0001 (perfil), com dois usuários. Cada bloco falha com erro se a regra quebrar.
\set ON_ERROR_STOP on

set role supabase_auth_admin;  -- como o serviço de login faz no cadastro
insert into auth.users (id, email, raw_user_meta_data) values
  ('00000000-0000-0000-0000-00000000000a', 'a@teste', '{"nome_exibicao": "  Ana  "}'),
  ('00000000-0000-0000-0000-00000000000b', 'b@teste', '{"nome_exibicao": ""}');
reset role;

-- 1. O perfil nasce com a conta, com o nome do cadastro (ou "Estudante").
do $$ begin
  assert (select nome_exibicao from public.perfil where id = '00000000-0000-0000-0000-00000000000a') = 'Ana',
         'perfil de A deveria se chamar Ana';
  assert (select nome_exibicao from public.perfil where id = '00000000-0000-0000-0000-00000000000b') = 'Estudante',
         'nome vazio deveria virar Estudante';
end $$;

-- 2. Visitante sem login não lê nada nem executa a exclusão.
set role anon;
do $$ begin
  begin
    perform * from public.perfil;
    raise exception 'anon conseguiu ler perfil';
  exception when insufficient_privilege then null;
  end;
  begin
    perform public.excluir_minha_conta();
    raise exception 'anon conseguiu chamar excluir_minha_conta';
  exception when insufficient_privilege then null;
  end;
end $$;
reset role;

-- 3. Usuário A só enxerga e altera o próprio perfil.
set role authenticated;
select set_config('request.jwt.claims', '{"sub": "00000000-0000-0000-0000-00000000000a"}', false);
do $$
declare n int;
begin
  assert (select count(*) from public.perfil) = 1, 'A deveria ver só 1 perfil';
  assert (select id from public.perfil) = '00000000-0000-0000-0000-00000000000a', 'A viu o perfil errado';

  update public.perfil set nome_exibicao = 'Invadido' where id = '00000000-0000-0000-0000-00000000000b';
  get diagnostics n = row_count;
  assert n = 0, 'A conseguiu alterar o perfil de B';

  update public.perfil set nome_exibicao = 'Ana Lima' where id = '00000000-0000-0000-0000-00000000000a';
  get diagnostics n = row_count;
  assert n = 1, 'A não conseguiu alterar o próprio nome';

  begin
    update public.perfil set id = '00000000-0000-0000-0000-00000000000c';
    raise exception 'A conseguiu trocar o id do perfil';
  exception when insufficient_privilege then null;
  end;
  begin
    update public.perfil set criado_em = now() - interval '1 year';
    raise exception 'A conseguiu mudar criado_em';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into public.perfil (id, nome_exibicao) values ('00000000-0000-0000-0000-00000000000c', 'X');
    raise exception 'A conseguiu inserir perfil';
  exception when insufficient_privilege then null;
  end;
  begin
    delete from public.perfil;
    raise exception 'A conseguiu apagar perfil pela API';
  exception when insufficient_privilege then null;
  end;
  begin
    update public.perfil set nome_exibicao = repeat('x', 41);
    raise exception 'nome com 41 caracteres foi aceito';
  exception when check_violation then null;
  end;
  begin
    update public.perfil set avatar_cor = 'red';
    raise exception 'cor inválida foi aceita';
  exception when check_violation then null;
  end;
  begin
    perform privado.criar_perfil();
    raise exception 'A conseguiu chamar função interna';
  exception when insufficient_privilege then null;
  end;
end $$;

-- 4. A exclui a própria conta: some a conta e o perfil de A; B continua intacto.
select public.excluir_minha_conta();
reset role;
do $$ begin
  assert not exists (select 1 from auth.users where id = '00000000-0000-0000-0000-00000000000a'), 'conta A não foi excluída';
  assert not exists (select 1 from public.perfil where id = '00000000-0000-0000-0000-00000000000a'), 'perfil A ficou';
  assert exists (select 1 from auth.users where id = '00000000-0000-0000-0000-00000000000b'), 'conta B foi afetada';
  assert (select atualizado_em >= criado_em from public.perfil where id = '00000000-0000-0000-0000-00000000000b'),
         'atualizado_em inconsistente';
end $$;

-- 5. Logado sem "sub" (token estranho) não exclui nada.
set role authenticated;
select set_config('request.jwt.claims', '{}', false);
do $$ begin
  begin
    perform public.excluir_minha_conta();
    raise exception 'exclusão sem usuário foi aceita';
  exception when insufficient_privilege then null;
  end;
end $$;
reset role;

-- 6. RLS ligado em todas as tabelas de public.
do $$ begin
  assert not exists (select 1 from pg_tables where schemaname = 'public' and not rowsecurity),
         'há tabela em public sem RLS';
end $$;

select 'OK: todos os testes de acesso da 0001 passaram' as resultado;
