-- Simulação MÍNIMA do que o Supabase já traz pronto, para testar as migrações num PostgreSQL comum.
-- NÃO aplicar no projeto real (lá estas peças já existem).
create role anon nologin;
create role authenticated nologin;
create schema auth;
grant usage on schema auth to anon, authenticated;
grant usage on schema public to anon, authenticated;
create table auth.users (
  id uuid primary key default gen_random_uuid(),
  email text unique,
  raw_user_meta_data jsonb default '{}'::jsonb
);
-- O serviço de login do Supabase grava em auth.users com um papel próprio, que não é dono das funções.
create role supabase_auth_admin nologin;
grant usage on schema auth to supabase_auth_admin;
grant select, insert, update, delete on auth.users to supabase_auth_admin;
-- Como no Supabase: o id do usuário vem das "claims" do token, guardadas na configuração da requisição.
create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claims', true)::json ->> 'sub', '')::uuid
$$;
-- O Supabase concede privilégios padrão em public para estes papéis; a migração precisa revogá-los.
alter default privileges in schema public grant all on tables to anon, authenticated;
alter default privileges in schema public grant execute on functions to anon, authenticated;
