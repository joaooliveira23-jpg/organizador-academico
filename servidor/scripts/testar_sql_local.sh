#!/usr/bin/env bash
# Testa as migrações do servidor num PostgreSQL 15+ local e descartável (Linux/WSL), sem tocar no projeto real.
# Uso: servidor/scripts/testar_sql_local.sh   (precisa de initdb/pg_ctl/psql no PATH, ou PG_BIN apontando para eles)
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${PG_BIN:-$(dirname "$(command -v pg_ctl)")}"
DIR="$(mktemp -d)"
PORTA="${PORTA:-54329}"
trap '"$BIN/pg_ctl" -D "$DIR/dados" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$DIR"' EXIT
"$BIN/initdb" -D "$DIR/dados" -U postgres --auth=trust >/dev/null
"$BIN/pg_ctl" -D "$DIR/dados" -o "-p $PORTA -k $DIR -c listen_addresses=''" -l "$DIR/log" -w start >/dev/null
PSQL=("$BIN/psql" -h "$DIR" -p "$PORTA" -U postgres -d postgres -v ON_ERROR_STOP=1 -q -X)
"${PSQL[@]}" -f "$RAIZ/supabase/tests/simulacao_supabase.sql"
for m in "$RAIZ"/supabase/migrations/*.sql; do "${PSQL[@]}" -f "$m"; done
for t in "$RAIZ"/supabase/tests/0*_test.sql; do "${PSQL[@]}" -t -f "$t"; done
