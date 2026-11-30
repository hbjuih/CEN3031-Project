CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,  -- "Adam" and "adam" are the same
    email         TEXT NOT NULL,
    password      TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'member',       -- 'member' or 'admin'
    name          TEXT NOT NULL DEFAULT '',
    birthday      TEXT NOT NULL DEFAULT '',             -- YYYY-MM-DD
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notebooks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (owner_id, name)
);

CREATE TABLE IF NOT EXISTS notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    notebook_id INTEGER REFERENCES notebooks(id) ON DELETE SET NULL,
    title      TEXT NOT NULL,
    content    TEXT NOT NULL DEFAULT '',                -- editor HTML
    is_public  INTEGER NOT NULL DEFAULT 0,              -- 1 = public  0 = private
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS note_tags (
    note_id INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    tag     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tags (
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tag      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS note_users (
    note_id INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (note_id, user_id)
);
