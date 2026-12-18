-- Makes the local SQLite import safe to re-run without duplicating expenses.
CREATE TABLE IF NOT EXISTS tidb_import_ledger (
  source_key CHAR(64) NOT NULL,
  source_expense_id INTEGER NOT NULL,
  tidb_expense_id INT UNSIGNED NOT NULL,
  PRIMARY KEY (source_key, source_expense_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
