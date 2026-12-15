# Migração do TiDB

Esta migração prepara o banco TiDB que já contém a tabela `gastos` para o app com autenticação. Ela cria `usuarios`, adiciona `gastos.usuario_id` anulável e cria um índice. Não apaga nem reescreve os gastos existentes.

Antes de executá-la:

1. Faça uma exportação/backup do banco pelo console do TiDB Cloud.
2. Confirme que o banco selecionado é `leaftrail` e que `gastos` ainda não tem `usuario_id`.
3. Execute `001_add_users.sql` uma vez no SQL Editor.
4. Execute `002_sqlite_import_ledger.sql` para permitir importações locais repetíveis.

Os gastos antigos continuarão com `usuario_id = NULL` até a etapa explícita de importação/associação. Não os atribua a uma conta antes de conferir a cópia SQLite e evitar duplicatas.

## Importar a cópia SQLite

Depois de aplicar as duas migrations, copie `.env.tidb.example` para `.env.tidb`, preencha os dados de conexão do TiDB Cloud e o caminho do certificado CA baixado pelo console do TiDB. Esse arquivo é ignorado pelo Git.

Na raiz do projeto, execute:

```powershell
venv\Scripts\python.exe -m database.migrations.tidb.import_local_sqlite
```

O script importa a única conta e seus gastos da cópia `instance/leaf_trail.db`. Ele registra cada linha importada para que uma repetição não duplique esses gastos. Por padrão, os três gastos antigos do TiDB continuam sem usuário. Só depois de confirmar que são da mesma conta, repita com `--attach-unassigned` para associá-los.

O `database/schema.sql` da raiz é exclusivo do SQLite local e não deve ser executado no TiDB.
