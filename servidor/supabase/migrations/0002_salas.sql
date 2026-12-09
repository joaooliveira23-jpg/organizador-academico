-- Estudos em Grupo · fase 3 · salas privadas, membros, convites, permissões, histórico e denúncias
-- Aplicar DEPOIS da 0001: painel > SQL Editor > colar este arquivo inteiro > Run (uma vez).
-- Regras:
--   * Toda escrita passa por funções (RPC) que conferem papel, limites e validade; as tabelas só aceitam leitura
--     direta, filtrada por RLS, exceto a própria linha de permissões (o usuário liga e desliga o que compartilha).
--   * Quem não é membro de uma sala não vê nada dela: nem nome, nem membros, nem histórico.
--   * O código do convite nunca é guardado; só o hash SHA-256.

-- 0. Funções auxiliares usadas pelas regras de acesso (schema interno, sem acesso pela API)
grant usage on schema privado to authenticated;

-- 1. Tabelas
create table public.sala (
  id           uuid primary key default gen_random_uuid(),
  nome         text not null check (char_length(btrim(nome)) between 1 and 60),
  descricao    text not null default '' check (char_length(descricao) <= 200),
  icone        text not null default 'livro' check (char_length(icone) between 1 and 30),
  cor          text not null default '#22BDF2' check (cor ~ '^#[0-9A-Fa-f]{6}$'),
  dono_id      uuid not null references auth.users (id) on delete cascade,  -- excluir a conta apaga as salas dela
  criada_em    timestamptz not null default now(),
  arquivada_em timestamptz
);

create table public.membro (
  sala_id  uuid not null references public.sala (id) on delete cascade,
  usuario_id uuid not null references auth.users (id) on delete cascade,
  papel    text not null default 'membro' check (papel in ('dono', 'moderador', 'membro')),
  entrou_em timestamptz not null default now(),
  primary key (sala_id, usuario_id)
);
create index membro_usuario on public.membro (usuario_id);

create table public.convite (
  id          uuid primary key default gen_random_uuid(),
  sala_id     uuid not null references public.sala (id) on delete cascade,
  codigo_hash text not null unique,
  criado_por  uuid references auth.users (id) on delete set null,
  criado_em   timestamptz not null default now(),
  expira_em   timestamptz not null,
  usos_max    int not null check (usos_max between 1 and 50),
  usos        int not null default 0 check (usos >= 0),
  revogado_em timestamptz
);
create index convite_sala on public.convite (sala_id);

-- Tudo começa desligado: cada membro decide, sala por sala, o que compartilhar.
create table public.permissao (
  sala_id          uuid not null,
  usuario_id       uuid not null,
  tempo_total      boolean not null default false,
  tempo_disciplina boolean not null default false,
  tarefas_qtd      boolean not null default false,
  status_estudo    boolean not null default false,
  metas            boolean not null default false,
  ranking          boolean not null default false,
  atualizado_em    timestamptz not null default now(),
  primary key (sala_id, usuario_id),
  foreign key (sala_id, usuario_id) references public.membro (sala_id, usuario_id) on delete cascade
);

create table public.atividade_sala (
  id       bigint generated always as identity primary key,
  sala_id  uuid not null references public.sala (id) on delete cascade,
  ator_id  uuid references auth.users (id) on delete set null,
  alvo_id  uuid references auth.users (id) on delete set null,
  tipo     text not null check (tipo in ('sala_criada', 'sala_editada', 'sala_arquivada', 'sala_reativada',
                                         'entrou', 'saiu', 'removido', 'convite_criado', 'convite_revogado',
                                         'dono_transferido', 'papel_alterado')),
  detalhe  text not null default '' check (char_length(detalhe) <= 120),
  criado_em timestamptz not null default now()
);
create index atividade_sala_idx on public.atividade_sala (sala_id, criado_em desc);

create table public.denuncia (
  id             bigint generated always as identity primary key,
  sala_id        uuid not null references public.sala (id) on delete cascade,
  denunciante_id uuid references auth.users (id) on delete set null,
  denunciado_id  uuid references auth.users (id) on delete set null,
  motivo         text not null check (char_length(btrim(motivo)) between 5 and 500),
  criado_em      timestamptz not null default now()
);

-- Tentativas de convite inválido (freio contra quem tenta adivinhar códigos)
create table privado.tentativa_convite (
  usuario_id uuid not null,
  criado_em  timestamptz not null default now()
);
create index tentativa_convite_idx on privado.tentativa_convite (usuario_id, criado_em);

-- 2. Funções auxiliares das regras de acesso
create function privado.papel_na_sala(s uuid) returns text
  language sql stable security definer set search_path = '' as $$
  select m.papel from public.membro m where m.sala_id = s and m.usuario_id = (select auth.uid())
$$;
revoke execute on function privado.papel_na_sala(uuid) from public, anon;
grant execute on function privado.papel_na_sala(uuid) to authenticated;

-- 3. RLS: ligado em tudo; leitura só para membros; escrita só pelas funções abaixo
alter table public.sala enable row level security;
alter table public.membro enable row level security;
alter table public.convite enable row level security;
alter table public.permissao enable row level security;
alter table public.atividade_sala enable row level security;
alter table public.denuncia enable row level security;
alter table privado.tentativa_convite enable row level security;

create policy "sala: membros leem" on public.sala
  for select to authenticated using (privado.papel_na_sala(id) is not null);
create policy "membro: membros da mesma sala leem" on public.membro
  for select to authenticated using (privado.papel_na_sala(sala_id) is not null);
create policy "convite: dono e moderador leem" on public.convite
  for select to authenticated using (privado.papel_na_sala(sala_id) in ('dono', 'moderador'));
create policy "permissao: dono da linha le" on public.permissao
  for select to authenticated using (usuario_id = (select auth.uid()));
create policy "permissao: dono da linha altera" on public.permissao
  for update to authenticated using (usuario_id = (select auth.uid())) with check (usuario_id = (select auth.uid()));
create policy "atividade: membros leem" on public.atividade_sala
  for select to authenticated using (privado.papel_na_sala(sala_id) is not null);
create policy "denuncia: dono da sala le" on public.denuncia
  for select to authenticated using (privado.papel_na_sala(sala_id) = 'dono');

revoke all on table public.sala, public.membro, public.convite, public.permissao, public.atividade_sala,
  public.denuncia from anon, authenticated;
grant select on table public.sala, public.membro, public.atividade_sala, public.denuncia to authenticated;
grant select (id, sala_id, criado_por, criado_em, expira_em, usos_max, usos, revogado_em)
  on table public.convite to authenticated;  -- o hash do código não sai
grant select on table public.permissao to authenticated;
grant update (tempo_total, tempo_disciplina, tarefas_qtd, status_estudo, metas, ranking)
  on table public.permissao to authenticated;

create function privado.permissao_atualizada() returns trigger
  language plpgsql set search_path = '' as $$
begin
  new.atualizado_em := now();
  return new;
end $$;
create trigger permissao_atualizada before update on public.permissao
  for each row execute function privado.permissao_atualizada();

-- Colegas de sala podem ler o perfil uns dos outros (nome, cor e ícone)
create policy "perfil: colegas de sala leem" on public.perfil
  for select to authenticated using (exists (
    select 1 from public.membro eu join public.membro outro on outro.sala_id = eu.sala_id
    where eu.usuario_id = (select auth.uid()) and outro.usuario_id = perfil.id));

-- 4. Funções (RPC). Erros com mensagem em português, mostrada como está ao usuário.
create function privado.exigir_login() returns uuid
  language plpgsql stable set search_path = '' as $$
declare eu uuid := auth.uid();
begin
  if eu is null then raise exception 'Entre na sua conta para continuar.' using errcode = '42501'; end if;
  return eu;
end $$;

create function privado.exigir_papel(s uuid, papeis text[]) returns text
  language plpgsql stable security definer set search_path = '' as $$
declare p text;
begin
  select m.papel into p from public.membro m where m.sala_id = s and m.usuario_id = auth.uid();
  if p is null then raise exception 'Sala não encontrada.'; end if;
  if not p = any (papeis) then raise exception 'Você não tem permissão para fazer isso nesta sala.'; end if;
  return p;
end $$;

create function privado.registrar(s uuid, tipo text, alvo uuid default null, detalhe text default '') returns void
  language sql security definer set search_path = '' as $$
  insert into public.atividade_sala (sala_id, ator_id, alvo_id, tipo, detalhe)
  values (s, auth.uid(), alvo, tipo, left(coalesce(detalhe, ''), 120))
$$;

create function privado.validar_sala(nome text, descricao text, icone text, cor text) returns void
  language plpgsql immutable set search_path = '' as $$
begin
  if char_length(btrim(coalesce(nome, ''))) not between 1 and 60 then
    raise exception 'O nome da sala precisa ter de 1 a 60 caracteres.'; end if;
  if char_length(coalesce(descricao, '')) > 200 then
    raise exception 'A descrição pode ter no máximo 200 caracteres.'; end if;
  if coalesce(cor, '') !~ '^#[0-9A-Fa-f]{6}$' then raise exception 'Cor inválida.'; end if;
  if char_length(coalesce(icone, '')) not between 1 and 30 then raise exception 'Ícone inválido.'; end if;
end $$;

create function public.criar_sala(nome text, descricao text default '', icone text default 'livro',
                                  cor text default '#22BDF2') returns uuid
  language plpgsql security definer set search_path = '' as $$
declare eu uuid := privado.exigir_login(); nova uuid;
begin
  perform privado.validar_sala(nome, descricao, icone, cor);
  if (select count(*) from public.membro where usuario_id = eu) >= 10 then
    raise exception 'Você já está em 10 salas, o limite atual. Saia de uma para criar outra.'; end if;
  insert into public.sala (nome, descricao, icone, cor, dono_id)
  values (btrim(nome), btrim(coalesce(descricao, '')), icone, cor, eu) returning id into nova;
  insert into public.membro (sala_id, usuario_id, papel) values (nova, eu, 'dono');
  insert into public.permissao (sala_id, usuario_id) values (nova, eu);
  perform privado.registrar(nova, 'sala_criada');
  return nova;
end $$;

create function public.editar_sala(sala uuid, nome text, descricao text, icone text, cor text) returns void
  language plpgsql security definer set search_path = '' as $$
begin
  perform privado.exigir_login();
  perform privado.exigir_papel(sala, array['dono']);
  perform privado.validar_sala(nome, descricao, icone, cor);
  update public.sala s set nome = btrim(editar_sala.nome), descricao = btrim(coalesce(editar_sala.descricao, '')),
         icone = editar_sala.icone, cor = editar_sala.cor
   where s.id = editar_sala.sala;
  perform privado.registrar(sala, 'sala_editada');
end $$;

create function public.arquivar_sala(sala uuid, arquivar boolean) returns void
  language plpgsql security definer set search_path = '' as $$
begin
  perform privado.exigir_login();
  perform privado.exigir_papel(sala, array['dono']);
  update public.sala s set arquivada_em = case when arquivar then now() end where s.id = arquivar_sala.sala;
  if arquivar then  -- sala arquivada não recebe gente nova
    update public.convite c set revogado_em = now() where c.sala_id = arquivar_sala.sala and c.revogado_em is null;
  end if;
  perform privado.registrar(sala, case when arquivar then 'sala_arquivada' else 'sala_reativada' end);
end $$;

create function public.excluir_sala(sala uuid) returns void
  language plpgsql security definer set search_path = '' as $$
begin
  perform privado.exigir_login();
  perform privado.exigir_papel(sala, array['dono']);
  delete from public.sala s where s.id = excluir_sala.sala;
end $$;

-- Alfabeto sem letras e números parecidos (sem 0/O, 1/I/L): 31 símbolos, 10 caracteres (cerca de 49 bits).
create function public.gerar_convite(sala uuid, validade_dias int default 7, usos_max int default 10) returns text
  language plpgsql volatile security definer set search_path = '' as $$
declare
  alfabeto constant text := 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
  bytes bytea := uuid_send(gen_random_uuid()) || uuid_send(gen_random_uuid());
  codigo text := '';
  i int;
begin
  perform privado.exigir_login();
  perform privado.exigir_papel(sala, array['dono', 'moderador']);
  if (select arquivada_em from public.sala s where s.id = gerar_convite.sala) is not null then
    raise exception 'Esta sala está arquivada; reative-a para convidar pessoas.'; end if;
  if validade_dias not between 1 and 30 then raise exception 'A validade precisa ser de 1 a 30 dias.'; end if;
  if usos_max not between 1 and 50 then raise exception 'O número de usos precisa ser de 1 a 50.'; end if;
  if (select count(*) from public.convite c where c.sala_id = gerar_convite.sala and c.revogado_em is null
        and c.expira_em > now() and c.usos < c.usos_max) >= 20 then
    raise exception 'Esta sala já tem 20 convites ativos. Revogue algum antes de criar outro.'; end if;
  for i in 0..9 loop
    codigo := codigo || substr(alfabeto, (get_byte(bytes, i) % 31) + 1, 1);
  end loop;
  insert into public.convite (sala_id, codigo_hash, criado_por, expira_em, usos_max)
  values (sala, encode(sha256(convert_to(codigo, 'UTF8')), 'hex'), auth.uid(),
          now() + make_interval(days => validade_dias), usos_max);
  perform privado.registrar(sala, 'convite_criado');
  return substr(codigo, 1, 5) || '-' || substr(codigo, 6, 5);
end $$;

create function public.revogar_convite(convite uuid) returns void
  language plpgsql security definer set search_path = '' as $$
declare s uuid;
begin
  perform privado.exigir_login();
  select c.sala_id into s from public.convite c where c.id = revogar_convite.convite;
  if s is null then raise exception 'Convite não encontrado.'; end if;
  perform privado.exigir_papel(s, array['dono', 'moderador']);
  update public.convite c set revogado_em = coalesce(c.revogado_em, now()) where c.id = revogar_convite.convite;
  perform privado.registrar(s, 'convite_revogado');
end $$;

create function public.entrar_por_convite(codigo text) returns uuid
  language plpgsql security definer set search_path = '' as $$
declare
  eu uuid := privado.exigir_login();
  limpo text := upper(regexp_replace(coalesce(codigo, ''), '[^A-Za-z0-9]', '', 'g'));
  c public.convite;
begin
  if (select count(*) from privado.tentativa_convite t
       where t.usuario_id = eu and t.criado_em > now() - interval '15 minutes') >= 10 then
    raise exception 'Muitas tentativas com códigos inválidos. Aguarde 15 minutos.'; end if;
  select * into c from public.convite x where x.codigo_hash = encode(sha256(convert_to(limpo, 'UTF8')), 'hex')
    for update;
  if c.id is null or c.revogado_em is not null or c.expira_em <= now() or c.usos >= c.usos_max then
    -- devolve vazio em vez de erro: um erro desfaria o registro da tentativa (o app mostra a mensagem)
    insert into privado.tentativa_convite (usuario_id) values (eu);
    return null;
  end if;
  if exists (select 1 from public.membro m where m.sala_id = c.sala_id and m.usuario_id = eu) then
    return c.sala_id;  -- já é membro: nada muda e o convite não é gasto
  end if;
  if (select count(*) from public.membro m where m.usuario_id = eu) >= 10 then
    raise exception 'Você já está em 10 salas, o limite atual. Saia de uma para entrar nesta.'; end if;
  if (select count(*) from public.membro m where m.sala_id = c.sala_id) >= 50 then
    raise exception 'Esta sala está cheia (50 membros).'; end if;
  insert into public.membro (sala_id, usuario_id, papel) values (c.sala_id, eu, 'membro');
  insert into public.permissao (sala_id, usuario_id) values (c.sala_id, eu);
  update public.convite x set usos = x.usos + 1 where x.id = c.id;
  perform privado.registrar(c.sala_id, 'entrou');
  return c.sala_id;
end $$;

create function public.sair_da_sala(sala uuid) returns void
  language plpgsql security definer set search_path = '' as $$
declare p text;
begin
  perform privado.exigir_login();
  p := privado.exigir_papel(sala, array['dono', 'moderador', 'membro']);
  if p = 'dono' then
    if (select count(*) from public.membro m where m.sala_id = sair_da_sala.sala) > 1 then
      raise exception 'Você é o dono. Transfira a sala para outro membro antes de sair, ou exclua a sala.'; end if;
    delete from public.sala s where s.id = sair_da_sala.sala;  -- era o único membro
    return;
  end if;
  delete from public.membro m where m.sala_id = sair_da_sala.sala and m.usuario_id = auth.uid();
  perform privado.registrar(sala, 'saiu');
end $$;

create function public.remover_membro(sala uuid, usuario uuid) returns void
  language plpgsql security definer set search_path = '' as $$
declare meu text; dele text;
begin
  perform privado.exigir_login();
  meu := privado.exigir_papel(sala, array['dono', 'moderador']);
  select m.papel into dele from public.membro m where m.sala_id = remover_membro.sala and m.usuario_id = usuario;
  if dele is null then raise exception 'Essa pessoa não é membro da sala.'; end if;
  if usuario = auth.uid() then raise exception 'Para sair, use Sair da sala.'; end if;
  if dele = 'dono' or (meu = 'moderador' and dele = 'moderador') then
    raise exception 'Você não tem permissão para remover essa pessoa.'; end if;
  delete from public.membro m where m.sala_id = remover_membro.sala and m.usuario_id = usuario;
  perform privado.registrar(sala, 'removido', usuario);
end $$;

create function public.definir_papel(sala uuid, usuario uuid, papel text) returns void
  language plpgsql security definer set search_path = '' as $$
begin
  perform privado.exigir_login();
  perform privado.exigir_papel(sala, array['dono']);
  if papel not in ('moderador', 'membro') then raise exception 'Papel inválido.'; end if;
  if usuario = auth.uid() then raise exception 'O dono não muda o próprio papel; use Transferir sala.'; end if;
  update public.membro m set papel = definir_papel.papel
   where m.sala_id = definir_papel.sala and m.usuario_id = usuario;
  if not found then raise exception 'Essa pessoa não é membro da sala.'; end if;
  perform privado.registrar(sala, 'papel_alterado', usuario, papel);
end $$;

create function public.transferir_sala(sala uuid, novo_dono uuid) returns void
  language plpgsql security definer set search_path = '' as $$
begin
  perform privado.exigir_login();
  perform privado.exigir_papel(sala, array['dono']);
  if novo_dono = auth.uid() then raise exception 'Você já é o dono.'; end if;
  if not exists (select 1 from public.membro m where m.sala_id = transferir_sala.sala and m.usuario_id = novo_dono)
  then raise exception 'Essa pessoa não é membro da sala.'; end if;
  update public.membro m set papel = 'moderador' where m.sala_id = transferir_sala.sala and m.usuario_id = auth.uid();
  update public.membro m set papel = 'dono' where m.sala_id = transferir_sala.sala and m.usuario_id = novo_dono;
  update public.sala s set dono_id = novo_dono where s.id = transferir_sala.sala;
  perform privado.registrar(sala, 'dono_transferido', novo_dono);
end $$;

create function public.denunciar(sala uuid, usuario uuid, motivo text) returns void
  language plpgsql security definer set search_path = '' as $$
begin
  perform privado.exigir_login();
  perform privado.exigir_papel(sala, array['dono', 'moderador', 'membro']);
  if usuario = auth.uid() then raise exception 'Você não pode denunciar a si mesmo.'; end if;
  if not exists (select 1 from public.membro m where m.sala_id = denunciar.sala and m.usuario_id = usuario) then
    raise exception 'Essa pessoa não é membro da sala.'; end if;
  if char_length(btrim(coalesce(motivo, ''))) not between 5 and 500 then
    raise exception 'Descreva o motivo em 5 a 500 caracteres.'; end if;
  if (select count(*) from public.denuncia d where d.denunciante_id = auth.uid()
        and d.criado_em > now() - interval '1 day') >= 10 then
    raise exception 'Limite de denúncias por dia atingido.'; end if;
  insert into public.denuncia (sala_id, denunciante_id, denunciado_id, motivo)
  values (sala, auth.uid(), usuario, btrim(motivo));
end $$;

-- Leituras prontas para as telas (uma chamada cada, para economizar requisições)
create function public.minhas_salas() returns table (
  id uuid, nome text, descricao text, icone text, cor text, papel text, membros int, criada_em timestamptz,
  arquivada_em timestamptz)
  language sql stable security definer set search_path = '' as $$
  select s.id, s.nome, s.descricao, s.icone, s.cor, m.papel,
         (select count(*)::int from public.membro x where x.sala_id = s.id), s.criada_em, s.arquivada_em
    from public.membro m join public.sala s on s.id = m.sala_id
   where m.usuario_id = auth.uid()
   order by s.arquivada_em nulls first, s.nome
$$;

create function public.membros_da_sala(sala uuid) returns table (
  usuario_id uuid, nome_exibicao text, avatar_cor text, avatar_icone text, papel text, entrou_em timestamptz,
  sou_eu boolean)
  language plpgsql stable security definer set search_path = '' as $$
begin
  perform privado.exigir_papel(sala, array['dono', 'moderador', 'membro']);
  return query
    select m.usuario_id, coalesce(p.nome_exibicao, 'Estudante'), coalesce(p.avatar_cor, '#22BDF2'),
           coalesce(p.avatar_icone, 'estudante'), m.papel, m.entrou_em, m.usuario_id = auth.uid()
      from public.membro m left join public.perfil p on p.id = m.usuario_id
     where m.sala_id = membros_da_sala.sala
     order by case m.papel when 'dono' then 0 when 'moderador' then 1 else 2 end, p.nome_exibicao;
end $$;

create function public.historico_da_sala(sala uuid, limite int default 50) returns table (
  tipo text, ator text, alvo text, detalhe text, criado_em timestamptz)
  language plpgsql stable security definer set search_path = '' as $$
begin
  perform privado.exigir_papel(sala, array['dono', 'moderador', 'membro']);
  return query
    select a.tipo, coalesce(pa.nome_exibicao, 'Alguém que saiu'), pb.nome_exibicao, a.detalhe, a.criado_em
      from public.atividade_sala a
      left join public.perfil pa on pa.id = a.ator_id
      left join public.perfil pb on pb.id = a.alvo_id
     where a.sala_id = historico_da_sala.sala
     order by a.criado_em desc, a.id desc
     limit least(greatest(limite, 1), 200);
end $$;

-- Execução: só usuários logados; visitante sem login não chama nada.
do $$
declare f text;
begin
  foreach f in array array[
    'public.criar_sala(text,text,text,text)', 'public.editar_sala(uuid,text,text,text,text)',
    'public.arquivar_sala(uuid,boolean)', 'public.excluir_sala(uuid)', 'public.gerar_convite(uuid,int,int)',
    'public.revogar_convite(uuid)', 'public.entrar_por_convite(text)', 'public.sair_da_sala(uuid)',
    'public.remover_membro(uuid,uuid)', 'public.definir_papel(uuid,uuid,text)', 'public.transferir_sala(uuid,uuid)',
    'public.denunciar(uuid,uuid,text)', 'public.minhas_salas()', 'public.membros_da_sala(uuid)',
    'public.historico_da_sala(uuid,int)']
  loop
    execute format('revoke execute on function %s from public, anon', f);
    execute format('grant execute on function %s to authenticated', f);
  end loop;
  foreach f in array array[
    'privado.exigir_login()', 'privado.exigir_papel(uuid,text[])', 'privado.registrar(uuid,text,uuid,text)',
    'privado.validar_sala(text,text,text,text)', 'privado.permissao_atualizada()']
  loop
    execute format('revoke execute on function %s from public, anon, authenticated', f);
  end loop;
end $$;
