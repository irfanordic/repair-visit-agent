#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
runtime=${RUNTIME:-podman}
if [ ! -e .db.env ]; then
    umask 077
    password=$(openssl rand -hex 24)
    printf 'REPAIR_PASSWORD=%s\n' "$password" > .db.env
fi
source .db.env
export POSTGRES_PASSWORD="$REPAIR_PASSWORD" MONGO_INITDB_ROOT_PASSWORD="$REPAIR_PASSWORD"
start() {
    name=$1
    shift
    if "$runtime" container inspect "$name" >/dev/null 2>&1; then
        "$runtime" start "$name"
    else
        "$runtime" run -d --name "$name" "$@"
    fi
}
start repair-pg -p 127.0.0.1:55432:5432 -e POSTGRES_PASSWORD -e POSTGRES_DB=repair \
    -v repair-pg-data:/var/lib/postgresql/data docker.io/library/postgres:16
start repair-mongo -p 127.0.0.1:57017:27017 -e MONGO_INITDB_ROOT_USERNAME=repair \
    -e MONGO_INITDB_ROOT_PASSWORD -v repair-mongo-data:/data/db docker.io/library/mongo:8.0
