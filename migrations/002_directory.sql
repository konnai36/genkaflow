CREATE TABLE IF NOT EXISTS companies (
 code TEXT PRIMARY KEY, name TEXT NOT NULL, closing INTEGER NOT NULL CHECK(closing BETWEEN 1 AND 12),
 founded TEXT, active BOOLEAN NOT NULL
);
INSERT INTO companies VALUES ('DEFAULT','既存会社',3,NULL,TRUE) ON CONFLICT(code) DO NOTHING;
CREATE TABLE IF NOT EXISTS accounts (
 login TEXT PRIMARY KEY, company TEXT NOT NULL REFERENCES companies(code),
 role TEXT NOT NULL CHECK(role IN ('viewer','editor','reviewer')), active BOOLEAN NOT NULL, digest TEXT NOT NULL
);
