CREATE TABLE IF NOT EXISTS gastos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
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
