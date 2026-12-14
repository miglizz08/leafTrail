CREATE TABLE IF NOT EXISTS usuarios (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  nome TEXT NOT NULL,
  senha_hash TEXT NOT NULL,
  email_verificado_em TEXT,
  token_verificacao_hash TEXT,
  token_verificacao_expira_em TEXT,
  token_reset_hash TEXT,
  token_reset_expira_em TEXT,
  criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS gastos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id INTEGER REFERENCES usuarios(id) ON DELETE CASCADE,
  data DATE NOT NULL,
  valor NUMERIC NOT NULL CHECK (valor > 0),
  categoria TEXT NOT NULL CHECK (categoria IN (
    'alimentacao',
    'transporte',
    'lazer',
    'contas_assinaturas',
    'outros'
  )),
  descricao TEXT CHECK (descricao IS NULL OR length(descricao) <= 255)
);

CREATE INDEX IF NOT EXISTS idx_gastos_usuario_data ON gastos(usuario_id, data DESC, id DESC);
