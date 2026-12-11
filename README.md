# Leaf Trail

Aplicação web para registrar e acompanhar gastos pessoais. O projeto usa Flask e SQLite, com interface responsiva para celular e computador.

## Funcionalidades

- Cadastrar gastos com data, valor, categoria e descrição.
- Listar, editar e excluir gastos.
- Consultar totais, gráficos e lançamentos por período.
- Validar os dados no servidor antes de gravar.

## Tecnologias

- Python 3.13+, Flask e SQLite (biblioteca padrão do Python)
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

O app cria automaticamente a pasta `instance`, o arquivo `instance/leaftrail.sqlite3` e a tabela `gastos` na primeira conexão. Para usar outro arquivo, defina `LEAFTRAIL_DATABASE` com caminho absoluto ou relativo à raiz do projeto. O banco não é versionado pelo Git.

## Publicação

A configuração de deploy fica em [`render.yaml`](render.yaml). Configure `LEAFTRAIL_DATABASE` para um caminho dentro de um volume persistente; sem armazenamento persistente, o arquivo SQLite pode ser perdido em reinicializações ou novos deploys.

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

[`database/schema.sql`](database/schema.sql) documenta a estrutura inicial. A aplicação também cria essa tabela automaticamente. Alterações futuras devem ser registradas como migrations em `database/migrations/`.

O app valida no servidor que o valor seja positivo, que a data seja válida, que a categoria esteja na lista permitida e que a descrição tenha no máximo 255 caracteres. Autenticação e dados separados por usuário ainda não fazem parte do MVP.
