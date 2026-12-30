#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
umask 077
mkdir -p .local-db/mongo
if [ ! -e .db.env ]; then
    printf 'REPAIR_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .db.env
fi
source .db.env
data=$PWD/.local-db
if [ ! -e "$data/pg/PG_VERSION" ]; then
    initdb -D "$data/pg" -U postgres --auth=scram-sha-256 --pwfile=<(echo "$REPAIR_PASSWORD")
fi
if ! pg_ctl -D "$data/pg" status >/dev/null; then
    pg_ctl -D "$data/pg" -l "$data/postgres.log" -o "-h 127.0.0.1 -p 55432 -k $data" start
fi
export PGPASSWORD="$REPAIR_PASSWORD" PGHOST=127.0.0.1 PGPORT=55432 PGUSER=postgres
if ! psql -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='repair'" | grep -q 1; then
    createdb repair
fi
if ! [ -s "$data/mongo/mongod.lock" ] || ! kill -0 "$(cat "$data/mongo/mongod.lock")" 2>/dev/null; then
    "${MONGOD:-$data/mongod}" --dbpath "$data/mongo" --logpath "$data/mongo.log" \
        --bind_ip 127.0.0.1 --port 57017 --auth --fork
fi
.venv/bin/python - <<'PY'
from pymongo import MongoClient
from pymongo.errors import OperationFailure
import os
with MongoClient('127.0.0.1',57017,serverSelectionTimeoutMS=5000) as client:
    try:
        client.admin.command("createUser","bootstrap",pwd=os.environ["PGPASSWORD"],
                             roles=[{"role":"userAdminAnyDatabase","db":"admin"}])
    except OperationFailure as exc:
        if exc.code not in (13,51003):
            raise
with MongoClient("127.0.0.1",57017,username="bootstrap",password=os.environ["PGPASSWORD"],authSource="admin") as admin:
    if not admin.admin.command("usersInfo","repair")["users"]:
        admin.admin.command("createUser","repair",pwd=os.environ["PGPASSWORD"],
                            roles=[{"role":"readWrite","db":"repair"}])
PY
