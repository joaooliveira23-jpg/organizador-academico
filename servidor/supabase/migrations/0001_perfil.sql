-- Estudos em Grupo · fase 2 · perfil e exclusão de conta
-- Aplicar no projeto Supabase: painel > SQL Editor > colar este arquivo inteiro > Run (uma vez).
-- Regras: RLS ligado em todas as tabelas; o app usa só a chave pública; nada aqui é acessível sem login.

-- Funções internas ficam num schema que a API não expõe.
create schema if not exists privado;
revoke all on schema privado from public, anon, authenticated;

-- 1. Perfil: só o que aparece para os colegas (nome, cor e ícone do avatar) e o fuso, para exibição.
create table public.perfil (
  id            uuid primary key references auth.users (id) on delete cascade,
  nome_exibicao text not null check (char_length(nome_exibicao) between 1 and 40),
  avatar_cor    text not null default '#22BDF2' check (avatar_cor ~ '^#[0-9A-Fa-f]{6}$'),
  avatar_icone  text not null default 'estudante' check (char_length(avatar_icone) between 1 and 30),
  fuso          text not null default 'America/Sao_Paulo' check (char_length(fuso) between 1 and 64),
  criado_em     timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);

alter table public.perfil enable row level security;

-- Nas fases seguintes, membros de uma mesma sala também poderão ler o perfil uns dos outros.
create policy "perfil: dono le" on public.perfil
  for select to authenticated using ((select auth.uid()) = id);
create policy "perfil: dono altera" on public.perfil
  for update to authenticated using ((select auth.uid()) = id) with check ((select auth.uid()) = id);
-- Sem policy de insert/delete: o perfil nasce com a conta (gatilho abaixo) e some com ela (on delete cascade).

-- Privilégios mínimos: visitante sem login não vê nada; logado só altera os campos editáveis.
revoke all on table public.perfil from anon, authenticated;
grant select on table public.perfil to authenticated;
grant update (nome_exibicao, avatar_cor, avatar_icone, fuso) on table public.perfil to authenticated;

create function privado.perfil_atualizado() returns trigger
  language plpgsql set search_path = '' as $$
begin
  new.atualizado_em := now();
  return new;
end $$;

create trigger perfil_atualizado before update on public.perfil
  for each row execute function privado.perfil_atualizado();

-- 2. O perfil é criado junto com a conta, com o nome enviado no cadastro (ou "Estudante").
create function privado.criar_perfil() returns trigger
  language plpgsql security definer set search_path = '' as $$
begin
  insert into public.perfil (id, nome_exibicao)
  values (new.id, coalesce(nullif(left(btrim(new.raw_user_meta_data ->> 'nome_exibicao'), 40), ''), 'Estudante'));
  return new;
end $$;

revoke execute on function privado.criar_perfil() from public, anon, authenticated;

create trigger ao_criar_usuario after insert on auth.users
  for each row execute function privado.criar_perfil();

-- 3. Excluir a própria conta (e, em cascata, o perfil). Só o próprio usuário logado.
create function public.excluir_minha_conta() returns void
  language plpgsql security definer set search_path = '' as $$
declare
  eu uuid := auth.uid();
begin
  if eu is null then
    raise exception 'login necessario' using errcode = '42501';
  end if;
  delete from auth.users where id = eu;
end $$;

revoke execute on function public.excluir_minha_conta() from public, anon;
grant execute on function public.excluir_minha_conta() to authenticated;
