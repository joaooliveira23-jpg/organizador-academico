import shutil
import sqlite3
from datetime import datetime
from pathlib import Path


def fazer_backup(conn, pasta) -> Path:
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"organizador-{datetime.now():%Y%m%d-%H%M%S}.db"
    d = sqlite3.connect(destino)
    try:
        conn.backup(d)
    finally:
        d.close()
    return destino


def validar_backup(arquivo) -> bool:
    try:
        c = sqlite3.connect(f"file:{Path(arquivo).as_posix()}?mode=ro", uri=True)
        try:
            ok = c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            return ok and c.execute("SELECT 1 FROM sqlite_master WHERE name='tarefa'").fetchone() is not None
        finally:
            c.close()
    except sqlite3.Error:
        return False


def restaurar(arquivo, db_path, pasta_seguranca):
    """Troca o banco pelo backup. A conexão aberta deve ser fechada antes. Guarda cópia do banco atual."""
    if not validar_backup(arquivo):
        raise ValueError("Arquivo de backup inválido ou corrompido.")
    seguranca = None
    if Path(db_path).exists():
        Path(pasta_seguranca).mkdir(parents=True, exist_ok=True)
        seguranca = Path(pasta_seguranca) / f"antes-da-restauracao-{datetime.now():%Y%m%d-%H%M%S}.db"
        shutil.copy2(db_path, seguranca)
    shutil.copy2(arquivo, db_path)
    return seguranca
