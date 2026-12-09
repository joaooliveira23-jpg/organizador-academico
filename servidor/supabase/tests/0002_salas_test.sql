-- Testes de acesso da migração 0002 (salas). A = dono, B = convidado, C = de fora, D = quarto usuário.
\set ON_ERROR_STOP on
\set A '00000000-0000-0000-0000-0000000000a1'
\set B '00000000-0000-0000-0000-0000000000b1'
\set C '00000000-0000-0000-0000-0000000000c1'
\set D '00000000-0000-0000-0000-0000000000d1'

set role supabase_auth_admin;
insert into auth.users (id, email, raw_user_meta_data) values
  (:'A', 'a1@t', '{"nome_exibicao": "Ana"}'), (:'B', 'b1@t', '{"nome_exibicao": "Bruno"}'),
  (:'C', 'c1@t', '{"nome_exibicao": "Carla"}'), (:'D', 'd1@t', '{"nome_exibicao": "Diego"}');
reset role;

-- Visitante sem login não chama nada
set role anon;
do $$ begin
  begin perform public.criar_sala('X'); raise exception 'anon criou sala';
  exception when insufficient_privilege then null; end;
  begin perform public.minhas_salas(); raise exception 'anon listou salas';
  exception when insufficient_privilege then null; end;
end $$;
reset role;

-- 1. A cria a sala e um convite
set role authenticated;
select set_config('request.jwt.claims', json_build_object('sub', :'A')::text, false) \g /dev/null
select public.criar_sala('  Turma de Computação ', 'Revisão para a P2', 'livro', '#A879FF') as sala \gset
do $$ begin
  assert (select count(*) from public.minhas_salas()) = 1, 'A deveria ter 1 sala';
  assert (select papel from public.minhas_salas()) = 'dono', 'A deveria ser dono';
  assert (select nome from public.minhas_salas()) = 'Turma de Computação', 'nome não foi aparado';
  assert (select not (tempo_total or tempo_disciplina or tarefas_qtd or status_estudo or metas or ranking)
            from public.permissao), 'permissões deveriam começar desligadas';
  begin perform public.criar_sala('   '); raise exception 'nome vazio aceito';
  exception when raise_exception then null; end;
  begin perform public.criar_sala('Ok', '', 'livro', 'azul'); raise exception 'cor inválida aceita';
  exception when raise_exception then null; end;
end $$;
select public.gerar_convite(:'sala', 7, 10) as codigo \gset
select :'codigo' ~ '^[A-HJKMNP-Z2-9]{5}-[A-HJKMNP-Z2-9]{5}$' as formato_ok \gset
\if :formato_ok
\else
  \echo 'FALHA: formato do convite' :codigo
  select 1/0;
\endif
-- o código não fica no banco, só o hash; e o usuário logado não consegue ler nem o hash
do $$ begin
  begin perform codigo_hash from public.convite; raise exception 'hash do convite legível pela API';
  exception when insufficient_privilege then null; end;
end $$;
reset role;
select count(*) = 0 as sem_codigo_em_claro from public.convite where codigo_hash ~ '-' or length(codigo_hash) <> 64 \gset
\if :sem_codigo_em_claro
\else
  select 1/0;
\endif
set role authenticated;

-- 2. C, de fora, não vê nada da sala
select set_config('request.jwt.claims', json_build_object('sub', :'C')::text, false) \g /dev/null
select set_config('t.sala', :'sala', false) \g /dev/null
do $$
declare s uuid := current_setting('t.sala')::uuid;
begin
  assert (select count(*) from public.sala) = 0, 'C viu a sala';
  assert (select count(*) from public.membro) = 0, 'C viu membros';
  assert (select count(*) from public.atividade_sala) = 0, 'C viu o histórico';
  assert (select count(*) from public.convite) = 0, 'C viu convites';
  assert (select count(*) from public.perfil) = 1, 'C deveria ver só o próprio perfil';
  assert (select count(*) from public.minhas_salas()) = 0, 'C tem salas';
  begin perform * from public.membros_da_sala(s); raise exception 'C listou membros';
  exception when raise_exception then null; end;
  begin perform * from public.historico_da_sala(s); raise exception 'C leu o histórico';
  exception when raise_exception then null; end;
  begin perform public.gerar_convite(s); raise exception 'C gerou convite';
  exception when raise_exception then null; end;
  begin perform public.editar_sala(s, 'Invadida', '', 'livro', '#000000'); raise exception 'C editou a sala';
  exception when raise_exception then null; end;
  begin perform public.excluir_sala(s); raise exception 'C excluiu a sala';
  exception when raise_exception then null; end;
  begin update public.permissao set ranking = true; raise exception 'C não deveria ter linhas para alterar';
  exception when raise_exception then null; end;
end $$;

-- 3. B entra com o código digitado de outro jeito (minúsculas, sem hífen, com espaços)
select set_config('request.jwt.claims', json_build_object('sub', :'B')::text, false) \g /dev/null
select set_config('t.codigo', lower(replace(:'codigo', '-', ' ')), false) \g /dev/null
do $$
declare s uuid := current_setting('t.sala')::uuid;
begin
  assert public.entrar_por_convite(current_setting('t.codigo')) = s, 'B não entrou';
  assert public.entrar_por_convite(current_setting('t.codigo')) = s, 'reentrar deveria devolver a sala';
  assert (select membros from public.minhas_salas()) = 2, 'a sala deveria ter 2 membros';
  assert (select count(*) from public.membros_da_sala(s)) = 2, 'B deveria ver 2 membros';
  assert (select nome_exibicao from public.membros_da_sala(s) where papel = 'dono') = 'Ana', 'nome do dono';
  assert (select count(*) from public.perfil) = 2, 'B deveria ver o perfil da colega de sala';
  assert (select count(*) from public.historico_da_sala(s)) >= 3, 'histórico incompleto';
  assert (select count(*) from public.convite) = 0, 'membro comum não vê convites';
  -- membro comum não administra
  begin perform public.gerar_convite(s); raise exception 'B gerou convite como membro';
  exception when raise_exception then null; end;
  begin perform public.remover_membro(s, '00000000-0000-0000-0000-0000000000a1'); raise exception 'B removeu A';
  exception when raise_exception then null; end;
  begin perform public.definir_papel(s, '00000000-0000-0000-0000-0000000000b1', 'moderador');
    raise exception 'B se promoveu';
  exception when raise_exception then null; end;
  -- permissões: só a própria linha
  update public.permissao set tempo_total = true where sala_id = s;
  assert (select count(*) from public.permissao) = 1, 'B deveria ver só a própria permissão';
  assert (select tempo_total from public.permissao), 'B não ligou o tempo total';
  begin update public.permissao set sala_id = gen_random_uuid(); raise exception 'B trocou a sala da permissão';
  exception when insufficient_privilege then null; end;
end $$;
reset role;
do $$ begin
  assert (select usos from public.convite) = 1, 'o convite deveria ter 1 uso (reentrar não gasta)';
  assert (select count(*) from public.permissao where tempo_total) = 1, 'a permissão de A mudou?';
end $$;

-- 4. Convites inválidos: código errado, revogado, vencido, esgotado; e o freio de tentativas
set role authenticated;
select set_config('request.jwt.claims', json_build_object('sub', :'A')::text, false) \g /dev/null
select public.gerar_convite(:'sala', 7, 1) as cod_um \gset
select public.gerar_convite(:'sala', 7, 5) as cod_revogado \gset
select public.gerar_convite(:'sala', 1, 5) as cod_vencido \gset
do $$ begin
  perform public.revogar_convite((select id from public.convite order by criado_em desc offset 1 limit 1));
end $$;
reset role;
update public.convite set expira_em = now() - interval '1 minute'
 where id = (select id from public.convite order by criado_em desc limit 1);
set role authenticated;
select set_config('request.jwt.claims', json_build_object('sub', :'C')::text, false) \g /dev/null
select set_config('t.um', :'cod_um', false), set_config('t.rev', :'cod_revogado', false),
       set_config('t.venc', :'cod_vencido', false) \g /dev/null
do $$ begin
  assert public.entrar_por_convite('AAAAA-AAAAA') is null, 'código inventado aceito';
  assert public.entrar_por_convite(current_setting('t.rev')) is null, 'convite revogado aceito';
  assert public.entrar_por_convite(current_setting('t.venc')) is null, 'convite vencido aceito';
  assert public.entrar_por_convite(current_setting('t.um')) is not null, 'C não entrou com convite válido';
end $$;
select set_config('request.jwt.claims', json_build_object('sub', :'D')::text, false) \g /dev/null
do $$
declare i int;
begin
  assert public.entrar_por_convite(current_setting('t.um')) is null, 'convite de 1 uso usado duas vezes';
  for i in 1..9 loop perform public.entrar_por_convite('ZZZZZ-ZZZZZ'); end loop;
  begin perform public.entrar_por_convite('ZZZZZ-ZZZZZ'); raise exception 'sem freio de tentativas';
  exception when raise_exception then
    if sqlerrm not like 'Muitas tentativas%' then raise; end if;
  end;
end $$;

-- 5. Papéis: A promove B a moderador; moderador convida e remove membro comum, mas não o dono
select set_config('request.jwt.claims', json_build_object('sub', :'A')::text, false) \g /dev/null
do $$
declare s uuid := current_setting('t.sala')::uuid;
begin
  perform public.definir_papel(s, '00000000-0000-0000-0000-0000000000b1', 'moderador');
end $$;
-- C denuncia B antes de ser removido; só o dono vê a denúncia
select set_config('request.jwt.claims', json_build_object('sub', :'C')::text, false) \g /dev/null
do $$
declare s uuid := current_setting('t.sala')::uuid;
begin
  perform public.denunciar(s, '00000000-0000-0000-0000-0000000000b1', 'Mensagens ofensivas no grupo');
  assert (select count(*) from public.denuncia) = 0, 'denunciante não deveria ler denúncias';
  begin perform public.denunciar(s, '00000000-0000-0000-0000-0000000000c1', 'teste de auto denúncia');
    raise exception 'auto denúncia aceita';
  exception when raise_exception then null; end;
end $$;
select set_config('request.jwt.claims', json_build_object('sub', :'B')::text, false) \g /dev/null
do $$
declare s uuid := current_setting('t.sala')::uuid;
begin
  assert (select count(*) from public.denuncia) = 0, 'moderador não deveria ler denúncias';
  assert (select count(*) from public.convite) = 4, 'moderador deveria ver os convites';
  perform public.gerar_convite(s);
  begin perform public.remover_membro(s, '00000000-0000-0000-0000-0000000000a1');
    raise exception 'moderador removeu o dono';
  exception when raise_exception then null; end;
  perform public.remover_membro(s, '00000000-0000-0000-0000-0000000000c1');
end $$;
select set_config('request.jwt.claims', json_build_object('sub', :'C')::text, false) \g /dev/null
do $$ begin
  assert (select count(*) from public.sala) = 0, 'C removido ainda vê a sala';
  assert (select count(*) from public.minhas_salas()) = 0, 'C removido ainda lista a sala';
  assert (select count(*) from public.perfil) = 1, 'C removido ainda vê perfis da sala';
end $$;
select set_config('request.jwt.claims', json_build_object('sub', :'A')::text, false) \g /dev/null
do $$ begin
  assert (select count(*) from public.denuncia) = 1, 'o dono deveria ver a denúncia';
end $$;

-- 6. Dono não sai sem transferir; transferência; arquivamento; exclusão
do $$
declare s uuid := current_setting('t.sala')::uuid;
begin
  begin perform public.sair_da_sala(s); raise exception 'dono saiu deixando a sala sem dono';
  exception when raise_exception then
    if sqlerrm not like 'Você é o dono%' then raise; end if;
  end;
  perform public.transferir_sala(s, '00000000-0000-0000-0000-0000000000b1');
  assert (select papel from public.minhas_salas()) = 'moderador', 'A deveria virar moderador';
  perform public.sair_da_sala(s);
  assert (select count(*) from public.minhas_salas()) = 0, 'A deveria ter saído';
end $$;
select set_config('request.jwt.claims', json_build_object('sub', :'B')::text, false) \g /dev/null
do $$
declare s uuid := current_setting('t.sala')::uuid;
begin
  assert (select papel from public.minhas_salas()) = 'dono', 'B deveria ser o dono';
  perform public.arquivar_sala(s, true);
  assert (select count(*) from public.convite where revogado_em is null) = 0, 'convites ativos após arquivar';
  begin perform public.gerar_convite(s); raise exception 'convite em sala arquivada';
  exception when raise_exception then null; end;
  perform public.arquivar_sala(s, false);
  perform public.excluir_sala(s);
  assert (select count(*) from public.minhas_salas()) = 0, 'sala não foi excluída';
end $$;
reset role;
do $$ begin
  assert (select count(*) from public.membro) = 0 and (select count(*) from public.convite) = 0
     and (select count(*) from public.atividade_sala) = 0, 'sobrou dado da sala excluída';
end $$;

-- 7. Limite de 10 salas; excluir a conta apaga as salas que a pessoa criou
set role authenticated;
select set_config('request.jwt.claims', json_build_object('sub', :'D')::text, false) \g /dev/null
do $$
declare i int;
begin
  for i in 1..10 loop perform public.criar_sala('Sala ' || i); end loop;
  begin perform public.criar_sala('Sala 11'); raise exception 'passou do limite de 10 salas';
  exception when raise_exception then
    if sqlerrm not like 'Você já está em 10 salas%' then raise; end if;
  end;
  perform public.excluir_minha_conta();
end $$;
reset role;
do $$ begin
  assert (select count(*) from public.sala) = 0, 'salas da conta excluída ficaram';
  assert not exists (select 1 from pg_tables where schemaname in ('public', 'privado') and not rowsecurity),
         'há tabela sem RLS';
end $$;

select 'OK: todos os testes de acesso da 0002 passaram' as resultado;
