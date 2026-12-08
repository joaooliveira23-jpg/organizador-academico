import sqlite3
from pathlib import Path

MIGRACOES = Path(__file__).parent / "migracoes"


def _versao(c):
    return c.execute("PRAGMA user_version").fetchone()[0]


def _scripts():
    return [(int(f.stem.split("_")[0]), f) for f in sorted(MIGRACOES.glob("*.sql"))]


def conectar(caminho) -> sqlite3.Connection:
    c = sqlite3.connect(caminho)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    atual = _versao(c)
    if atual > 0 and any(n > atual for n, _ in _scripts()) and str(caminho) != ":memory:":
        d = sqlite3.connect(f"{caminho}.pre-v{atual}.bak")  # cópia de segurança antes de atualizar o banco
        try:
            c.backup(d)
        finally:
            d.close()
    migrar(c)
    return c


def migrar(c: sqlite3.Connection) -> None:
    """Aplica, em ordem, os scripts NNN_*.sql ainda não aplicados (PRAGMA user_version)."""
    atual = _versao(c)
    for n, f in _scripts():
        if n > atual:
            try:
                c.executescript(f"BEGIN;{f.read_text(encoding='utf-8')};PRAGMA user_version={n};COMMIT;")
            except Exception:
                if c.in_transaction:
                    c.rollback()
                raise
