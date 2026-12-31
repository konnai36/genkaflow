CREATE TABLE IF NOT EXISTS inventory_adjustments (
    period TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES products(code),
    delta INTEGER NOT NULL CHECK(delta BETWEEN -1000000 AND 1000000 AND delta <> 0),
    reason TEXT NOT NULL,
    PRIMARY KEY(period, code)
);
