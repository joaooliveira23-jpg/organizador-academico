# Servidor do Estudos em Grupo (Supabase Free)

Tudo aqui é gratuito e nada pede cartão. O app só conhece o **endereço do projeto** e a **chave pública**;
a chave secreta fica só com você e nunca entra no app nem neste repositório.

## 1. Criar o projeto (uma vez, ~10 minutos)

Os nomes dos menus abaixo são os do painel em dezembro de 2026 e podem mudar um pouco.

1. Crie uma conta em https://supabase.com (plano Free; não cadastre cartão).
2. **New project**: nome `organizador-academico`, região **South America (São Paulo)** se aparecer no plano
   gratuito, e uma senha forte para o banco (guarde num gerenciador de senhas; o app não usa essa senha).
3. **Authentication > Sign In / Providers > Email**:
   - deixe **Confirm email** ligado;
   - **Minimum password length**: 8 (o app já exige 8, com letras e números).
4. **SQL Editor > New query**: cole o conteúdo de `supabase/migrations/0001_perfil.sql` e clique em **Run**.
   Deve aparecer "Success. No rows returned".
5. **Advisors > Security Advisor**: não deve haver alerta de tabela sem RLS.
6. **Project Settings > API Keys**: copie a **Publishable key** (`sb_publishable_...`) e, em **Data API**, o
   **Project URL** (`https://xxxx.supabase.co`).
7. No app: **Configurações > Estudos em Grupo** > marque **Ativar** > cole o endereço e a chave pública >
   **Salvar servidor**. Depois abra **Estudos em Grupo** e crie sua conta.

## 2. Limites que você vai notar

- **E-mails:** o envio embutido do Supabase manda só **2 e-mails por hora** por projeto. Para testar sozinho,
  basta. Antes de convidar a turma, configure um SMTP gratuito (Authentication > Emails > SMTP Settings);
  isso é uma decisão sua e fica para a fase 3.
- **Link de confirmação:** depois de confirmar, o navegador pode abrir uma página que não carrega
  (`localhost:3000`). A confirmação já foi feita; volte ao app e clique em Entrar.
- **Pausa:** o projeto gratuito é pausado após 1 semana sem uso. Basta reativá-lo no painel; o app continua
  funcionando offline enquanto isso. A consulta diária automática entra numa fase seguinte.

## 3. Testar as regras de acesso sem tocar no projeto real

`scripts/testar_sql_local.sh` cria um PostgreSQL descartável, simula as peças do Supabase
(`supabase/tests/simulacao_supabase.sql`) e roda os testes de acesso com dois usuários
(`supabase/tests/0*_test.sql`): visitante sem login não lê nada, um usuário não lê nem altera o perfil de outro,
não muda o próprio id e exclui só a própria conta. Precisa de Linux ou WSL com PostgreSQL 15+.

## Arquivos

| Arquivo | Para quê |
| --- | --- |
| `supabase/migrations/0001_perfil.sql` | Tabela `perfil` com RLS, criação automática do perfil no cadastro, `excluir_minha_conta()` |
| `supabase/tests/simulacao_supabase.sql` | Só para testes locais; **não** aplicar no projeto |
| `supabase/tests/0001_perfil_test.sql` | Testes de acesso da migração 0001 |
| `scripts/testar_sql_local.sh` | Roda os testes acima num PostgreSQL temporário |
