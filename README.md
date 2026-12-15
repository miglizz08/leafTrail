# Leaf Trail

## Conta e isolamento de dados

O app exige conta autenticada para acessar a dashboard. O cadastro libera acesso imediato com e-mail e senha, sem confirmação por link. Cada gasto pertence ao usuário que o criou. A recuperação de senha usa um link de uso único com expiração.

Configure `SECRET_KEY` fixo em produção. Com `APP_ENV=production`, a aplicação não inicia se essa chave estiver ausente. A configuração do Render declara esse ambiente e gera a chave. Para enviar e-mails de recuperação de senha, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` e `SMTP_STARTTLS=1`. Sem SMTP, o link de recuperação é registrado no log da aplicação para desenvolvimento.

Aplicação web para registrar e acompanhar gastos pessoais. O projeto usa Flask, SQLite local e TiDB Cloud em producao, com interface responsiva para celular e computador.

## Funcionalidades

- Cadastrar gastos com data, valor, categoria e descrição.
- Listar, editar e excluir gastos.
- Consultar totais, gráficos e lançamentos por período.
- Exportar todos os gastos em CSV para planilhas.
- Exportar relatório paginado de todos os gastos em PDF.
- Validar os dados no servidor antes de gravar.

## Tecnologias

- Python 3.13+, Flask, SQLite (biblioteca padrão do Python) e ReportLab para PDFs
- HTML, CSS e templates Jinja
- pytest e Playwright para testes
- Render para hospedar a aplicação web

## Instalação e execução local

No PowerShell, na pasta do projeto:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Na inicialização, o app cria as tabelas no arquivo SQLite. O caminho vem de `DATABASE_PATH`; localmente o padrão é `instance/leaf_trail.db`. O arquivo do banco não é versionado pelo Git.

## Publicação

O Render Web Service continua no plano gratuito e usa TiDB Cloud como banco remoto. Configure `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASSWORD` nas variáveis de ambiente do serviço. O banco local SQLite é usado quando `DB_HOST` não está definido.

Antes de conectar o app ao banco TiDB existente, faça backup e aplique uma vez a migration [`database/migrations/tidb/001_add_users.sql`](database/migrations/tidb/001_add_users.sql). Ela cria a tabela de usuários e adiciona `usuario_id` sem apagar os gastos legados. O schema em [`database/schema.sql`](database/schema.sql) é exclusivo do SQLite e não deve ser executado no TiDB.

A configuração do Render acompanha a branch `layout-novo-gasto`. As credenciais TiDB não devem ser salvas no Git; configure-as diretamente no painel do Render.

## Testes

Execute a suíte com:

```powershell
python -m pytest
```

O teste E2E abre Chromium pelo Playwright. Para instalar o navegador localmente uma vez:

```powershell
python -m playwright install chromium
```

## Banco de dados

[`database/schema.sql`](database/schema.sql) documenta a estrutura para bancos novos. A inicialização também inclui uma compatibilidade para bancos antigos que ainda não têm a coluna `usuario_id`. Arquivos em `database/migrations/` são aplicados manualmente; o Flask não executa esses arquivos automaticamente. Consulte [`database/migrations/README.md`](database/migrations/README.md) antes de alterar um banco existente.

Em um banco antigo, gastos sem `usuario_id` não são associados automaticamente a uma conta. Eles ficam fora das consultas isoladas por usuário até que uma decisão explícita de propriedade seja feita.

O app exige autenticação para acessar os gastos. Cada gasto pertence ao usuário que o criou. Os dados são validados no servidor: o valor deve ser positivo, a data válida, a categoria permitida e a descrição pode ter até 255 caracteres.

## Exportação

Use **Exportar CSV** ou **Exportar PDF** na dashboard para baixar todos os gastos cadastrados, independentemente do período selecionado. O CSV usa separador e números compatíveis com planilhas em português; o PDF inclui totais, lançamentos e paginação.
