# Migração do TiDB

Esta migração prepara o banco TiDB que já contém a tabela `gastos` para o app com autenticação. Ela cria `usuarios`, adiciona `gastos.usuario_id` anulável e cria um índice. Não apaga nem reescreve os gastos existentes.

Antes de executá-la:

1. Faça uma exportação/backup do banco pelo console do TiDB Cloud.
2. Confirme que o banco selecionado é `leaftrail` e que `gastos` ainda não tem `usuario_id`.
3. Execute `001_add_users.sql` uma vez no SQL Editor.

Os gastos antigos continuarão com `usuario_id = NULL` até a etapa explícita de importação/associação. Não os atribua a uma conta antes de conferir a cópia SQLite e evitar duplicatas.

O `database/schema.sql` da raiz é exclusivo do SQLite local e não deve ser executado no TiDB.
