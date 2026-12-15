# Migrations do banco SQLite

`../schema.sql` representa a estrutura usada para criar um banco novo. No início, a aplicação cria essa estrutura e, para bancos anteriores à autenticação, adiciona a coluna `usuario_id` à tabela `gastos` quando necessário. Isso não atribui os gastos já existentes a uma conta.

Os arquivos SQL desta pasta são aplicados manualmente. O Flask não os executa nem registra quais já foram aplicados.

## Convenção

- Nomeie os arquivos em ordem: `001_descricao.sql`, `002_descricao.sql` e assim por diante.
- Cada arquivo deve conter apenas a mudança daquela etapa.
- Inclua `BEGIN;` e `COMMIT;` no SQL para que a mudança seja aplicada como uma transação.
- Antes de aplicar uma migration, faça uma cópia do banco e confirme o caminho configurado em `DATABASE_PATH`.
- Execute cada migration uma única vez no banco correto. Com o caminho padrão, por exemplo:

```powershell
python -c "import sqlite3; db=sqlite3.connect('instance/leaf_trail.db'); db.executescript(open('database/migrations/001_descricao.sql', encoding='utf-8').read()); db.close()"
```

Se `DATABASE_PATH` apontar para outro arquivo, substitua `instance/leaf_trail.db` pelo caminho configurado. Revise o resultado antes de implantar o código que depende da mudança.

Nunca altere uma migration já aplicada. Para corrigir ou modificar o banco, crie a próxima migration e atualize `../schema.sql` para refletir a estrutura atual.

## Gastos anteriores à autenticação

Ao adicionar `usuario_id`, os gastos antigos permanecem com esse campo vazio. A aplicação não os exibe a nenhuma conta e não escolhe um proprietário automaticamente. Faça uma cópia do banco e defina quem deve ser dono desses dados antes de associá-los por SQL.
