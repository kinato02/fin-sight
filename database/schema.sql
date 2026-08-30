-- FinSight database schema

CREATE TABLE IF NOT EXISTS transactions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT NOT NULL,              -- YYYY-MM-DD
    description     TEXT NOT NULL,
    amount          REAL NOT NULL,               -- always stored positive
    type            TEXT NOT NULL CHECK(type IN ('income', 'expense')),
    category        TEXT NOT NULL,
    payment_method  TEXT,
    merchant        TEXT,
    notes           TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS budgets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    category        TEXT NOT NULL,
    month           TEXT NOT NULL,               -- YYYY-MM
    limit_amount    REAL NOT NULL,
    UNIQUE(category, month)
);

CREATE TABLE IF NOT EXISTS goals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    target_amount   REAL NOT NULL,
    current_amount  REAL NOT NULL DEFAULT 0,
    target_date     TEXT,                        -- YYYY-MM-DD, optional
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS goal_contributions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    goal_id         INTEGER NOT NULL REFERENCES goals(id) ON DELETE CASCADE,
    amount          REAL NOT NULL,
    date            TEXT NOT NULL,
    note            TEXT
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant        TEXT NOT NULL,
    amount          REAL NOT NULL,
    frequency       TEXT NOT NULL DEFAULT 'monthly',
    last_seen       TEXT,
    next_expected   TEXT,
    UNIQUE(merchant, amount)
);

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category);
CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(type);
