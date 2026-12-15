-- TiDB migration for an existing LeafTrail database containing only `gastos`.
-- Back up the TiDB cluster before running these statements.

CREATE TABLE IF NOT EXISTS usuarios (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL UNIQUE,
  nome VARCHAR(120) NOT NULL,
  senha_hash VARCHAR(255) NOT NULL,
  token_reset_hash CHAR(64) NULL,
  token_reset_expira_em VARCHAR(40) NULL,
  criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE gastos
  ADD COLUMN usuario_id INT UNSIGNED NULL;

CREATE INDEX idx_gastos_usuario_data
  ON gastos (usuario_id, data, id);
