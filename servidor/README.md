# Servidor do Estudos em Grupo (Supabase Free + Brevo Free)

Tudo aqui é gratuito e nada pede cartão. O app só conhece o **endereço do projeto** e a **chave pública**;
a chave secreta fica só com você e nunca entra no app nem neste repositório.
Os nomes dos menus abaixo são os do painel em dezembro de 2026 e podem mudar um pouco.

## 1. Projeto Supabase (uma vez)

1. Crie uma conta em https://supabase.com (plano Free; não cadastre cartão).
2. **New project**: nome `organizador-academico`, região **South America (São Paulo)** se aparecer, e uma senha forte
   para o banco (guarde num gerenciador de senhas; o app não usa essa senha).
3. **Authentication > Sign In / Providers > Email**: deixe **Confirm email** ligado e
   **Minimum password length** em 8.

## 2. Banco: aplicar as migrações, em ordem, uma vez cada

No painel: **SQL Editor > New query**. Abra o arquivo no seu computador (Bloco de Notas ou VS Code), copie **todo o
conteúdo** (não o nome do arquivo), cole no editor e clique em **Run**. Deve aparecer "Success. No rows returned".

| Ordem | Arquivo | O que cria | Versão do app |
| --- | --- | --- | --- |
| 1 | `supabase/migrations/0001_perfil.sql` | perfil, exclusão de conta | v31 |
| 2 | `supabase/migrations/0002_salas.sql` | salas, membros, convites, permissões, histórico, denúncias | v32 |

- Se o painel avisar de "operações destrutivas", pode confirmar: são comandos `revoke`, que só tiram permissões.
- Rodar a mesma migração duas vezes dá erro "already exists": é esperado, e nada é estragado.
- Depois de cada uma: **Advisors > Security Advisor** não deve apontar tabela sem RLS.

## 3. Endereço e chave pública para o app

1. No topo do projeto, clique em **Connect**: a janela mostra o endereço (`https://xxxx.supabase.co`) e a chave
   publishable (`sb_publishable_...`). A chave também fica em **Settings > API Keys**.
2. Sem o botão Connect: o endereço é `https://` + o código que aparece na barra do navegador depois de
   `/dashboard/project/` + `.supabase.co`. Use só o endereço base, sem `/rest/v1` no final.
3. No app: **Configurações > Estudos em Grupo** > **Ativar** > cole o endereço e a chave pública >
   **Salvar servidor**.

## 4. E-mail: Brevo (antes de convidar a turma)

O e-mail embutido do Supabase envia só **2 e-mails por hora** por projeto: serve para testar sozinho, mas não para a
turma confirmar o cadastro. O Brevo é gratuito para sempre, com **300 e-mails por dia**, sem cartão e sem precisar
de domínio próprio.

1. Crie uma conta em https://www.brevo.com (plano Free).
2. **Senders, Domains & Dedicated IPs > Senders**: cadastre e confirme o e-mail remetente (por exemplo, um Gmail
   criado só para o app, como `organizador.academico.app@gmail.com`).
3. **SMTP & API > SMTP**: gere uma **SMTP key**. Anote o servidor (`smtp-relay.brevo.com`), a porta (`587`) e o
   **Login** mostrado nessa página.
4. No Supabase: **Authentication > Emails > SMTP Settings** > ligue **Enable custom SMTP** e preencha:
   - Sender email: o remetente confirmado no passo 2; Sender name: `Organizador Acadêmico`;
   - Host `smtp-relay.brevo.com`, Port `587`, Username: o Login do passo 3, Password: a SMTP key.
5. **Authentication > Rate Limits**: com SMTP próprio o Supabase começa em 30 e-mails por hora; para uma turma isso
   basta. Não precisa mexer.
6. Teste criando uma conta nova pelo app com outro e-mail seu.

Se os e-mails caírem no spam (comum com remetente Gmail enviado por terceiros), peça para os colegas marcarem
"não é spam". Para abrir o app ao público no futuro, o caminho é um domínio próprio verificado no Brevo.

## 5. Limites que você vai notar

- **Pausa:** o projeto gratuito é pausado após 1 semana sem uso. Reative no painel; o app segue offline enquanto isso.
- **Salas:** até 10 salas por pessoa e 50 membros por sala; convites valem de 1 a 30 dias e de 1 a 50 usos.
- **Convite:** o código aparece só na hora em que é criado; o servidor guarda apenas uma versão embaralhada (hash).
  Depois de 10 códigos errados em 15 minutos, a pessoa espera 15 minutos.
- **Excluir conta** apaga também as salas que a pessoa criou, para todos os membros (o app avisa antes).

## 6. Testar as regras de acesso sem tocar no projeto real

`scripts/testar_sql_local.sh` cria um PostgreSQL descartável, simula as peças do Supabase
(`supabase/tests/simulacao_supabase.sql`) e roda os testes de acesso (`supabase/tests/0*_test.sql`): visitante sem
login não vê nada; quem não é membro não vê nem o nome da sala; membro comum não administra; moderador não remove o
dono; convites revogados, vencidos ou esgotados são recusados; cada um só mexe nas próprias permissões. Precisa de
Linux ou WSL com PostgreSQL 15+.
