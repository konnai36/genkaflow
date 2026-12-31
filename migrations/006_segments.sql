CREATE TABLE IF NOT EXISTS attribution (
 period TEXT NOT NULL, code TEXT NOT NULL, segment TEXT REFERENCES segments(code),
 name TEXT, PRIMARY KEY(period,code), FOREIGN KEY(period,code) REFERENCES monthly(period,code)
);
CREATE TABLE IF NOT EXISTS correspondence (
 previous TEXT PRIMARY KEY REFERENCES segments(code), current_code TEXT REFERENCES segments(code)
);
