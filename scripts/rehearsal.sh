#!/usr/bin/env bash
set -euo pipefail
# Use only a disposable local PostgreSQL service. Never reuse an existing database.
export DB_HOST=127.0.0.1 DB_USER=genka DB_NAME=gf_rehearsal_$$
pg() { docker exec -i "$1" "${@:2}"; }
container=${1:?test container name}
tmp=$(mktemp -d)
pg "$container" createdb -U genka "$DB_NAME"
python - <<'PY'
from app.db import connect,SCHEMA
with connect() as db:
    for stmt in SCHEMA: db.execute(stmt)
    db.execute("INSERT INTO products VALUES('OLD','旧商品',15)")
    db.execute("INSERT INTO monthly VALUES('2020-01','OLD',10,9,700,10,5,20,5,0,0)")
    db.execute("INSERT INTO expenses VALUES('2020-01',123,5)")
PY
snapshot() {
 pg "$container" psql -XAt -U genka -d "$1" -v ON_ERROR_STOP=1 -c "TABLE products; TABLE monthly; TABLE expenses"
}
snapshot "$DB_NAME" > "$tmp/before"
pg "$container" pg_dump -U genka -Fc "$DB_NAME" > "$tmp/base.dump"
python -m unittest discover -s tests -p test_directory.py
snapshot "$DB_NAME" | diff "$tmp/before" -
pg "$container" pg_dump -U genka -Fc "$DB_NAME" > "$tmp/new.dump"
for phase in base new; do
 dest="${DB_NAME}_$phase"
 pg "$container" createdb -U genka "$dest"
 pg "$container" pg_restore -e -U genka -d "$dest" < "$tmp/$phase.dump"
 snapshot "$dest" | diff "$tmp/before" -
 if [ "$phase" = base ]; then
   test "$(pg "$container" psql -XAt -U genka -d "$dest" -c "SELECT to_regclass('companies') IS NULL")" = t
 else
   test "$(pg "$container" psql -XAt -U genka -d "$dest" -c "SELECT count(*) FROM gf_sky.monthly")" = 96
 fi
done
echo "Verified migration, restore and pre-migration rollback in $DB_NAME"
# Run every regression in its own fresh database, including the legacy API.
export GF_CONTAINER="$container"
python - <<'PY'
import os,subprocess,unittest
suite=unittest.defaultTestLoader.discover("tests")
prefix=os.environ["DB_NAME"]
class Isolated(unittest.TextTestResult):
    def startTest(self,test):
        os.environ["DB_NAME"]=f"{prefix}_case{self.testsRun}"
        subprocess.run(["docker","exec",os.environ["GF_CONTAINER"],"createdb","-U","genka",os.environ["DB_NAME"]],check=True)
        super().startTest(test)
result=unittest.TextTestRunner(resultclass=Isolated,verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
PY
