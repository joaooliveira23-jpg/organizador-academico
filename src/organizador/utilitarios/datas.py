from datetime import date, datetime


def hoje() -> str:
    return date.today().isoformat()


def agora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fmt(iso) -> str:
    return "/".join(reversed(iso[:10].split("-"))) if iso else ""


def rotulo_prazo(dias: int) -> str:
    if dias < 0:
        return f"Atrasada {-dias}d"
    return "Hoje" if dias == 0 else "Falta 1 dia" if dias == 1 else f"Faltam {dias} dias"
