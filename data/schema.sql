CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    display_name  TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS categories (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    name            TEXT NOT NULL,
    operation_type  TEXT NOT NULL CHECK (operation_type IN ('expense', 'income')),
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE (user_id, operation_type, name)
);

CREATE TABLE IF NOT EXISTS transactions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    category_id     INTEGER NOT NULL,
    operation_type  TEXT NOT NULL CHECK (operation_type IN ('expense', 'income')),
    amount_minor    INTEGER NOT NULL CHECK (amount_minor > 0),
    currency        TEXT NOT NULL DEFAULT 'RUB' CHECK (length(currency) = 3),
    occurred_on     TEXT NOT NULL CHECK (date(occurred_on) IS NOT NULL),
    comment         TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS exchange_rates (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    rate_date       TEXT NOT NULL CHECK (date(rate_date) IS NOT NULL),
    base_currency   TEXT NOT NULL CHECK (length(base_currency) = 3),
    quote_currency  TEXT NOT NULL CHECK (length(quote_currency) = 3),
    rate            NUMERIC NOT NULL CHECK (rate > 0),
    fetched_at      TEXT NOT NULL DEFAULT (datetime('now')),

    CHECK (base_currency <> quote_currency),
    UNIQUE (rate_date, base_currency, quote_currency)
);

CREATE INDEX IF NOT EXISTS idx_transactions_user_date
    ON transactions(user_id, occurred_on);

CREATE INDEX IF NOT EXISTS idx_transactions_category
    ON transactions(category_id);

CREATE INDEX IF NOT EXISTS idx_transactions_user_type_date
    ON transactions(user_id, operation_type, occurred_on);

CREATE INDEX IF NOT EXISTS idx_exchange_rates_pair_date
    ON exchange_rates(base_currency, quote_currency, rate_date);
