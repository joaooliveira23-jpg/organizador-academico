import os
from pathlib import Path


def pasta_dados() -> Path:
    base = os.environ.get("ORGANIZADOR_DADOS") or Path(os.environ.get("APPDATA", Path.home())) / "OrganizadorAcademico"
    p = Path(base)
    (p / "backups").mkdir(parents=True, exist_ok=True)
    return p


def caminho_db() -> Path:
    return pasta_dados() / "organizador.db"
