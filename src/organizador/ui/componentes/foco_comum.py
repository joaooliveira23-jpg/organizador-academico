from PySide6.QtWidgets import QMessageBox

from organizador.ui.tema.foco_visual import hms, marcador  # noqa: F401  (reexportados para as outras telas)


def mmss(s):
    return f"{s // 60:02d}:{s % 60:02d}"


def duracao(s):
    """'45 s', '25 min', '1h 05min'. Abaixo de um minuto mostra segundos para não parecer que nada foi registrado."""
    if 0 < s < 60:
        return f"{s} s"
    h, m = divmod(s // 60, 60)
    return f"{h}h {m:02d}min" if h else f"{m} min"


def perguntar_concluir(parent, ctx, ev) -> bool:
    """Ao fim de uma sessão: o usuário decide se a tarefa também está concluída (o timer nunca conclui sozinho)."""
    if ev["tipo"] != "foco" or not ev["tarefa_id"]:
        return False
    t = ctx.tarefas.r.obter(ev["tarefa_id"])
    if not t or t["status"] == "concluida":
        return False
    if QMessageBox.question(parent, "Sessão registrada", f"Sessão de {duracao(ev['tempo_focado_s'])} registrada.\n\n"
                            f"Marcar a tarefa “{t['titulo']}” como concluída?") == QMessageBox.StandardButton.Yes:
        ctx.tarefas.concluir(t["id"])
        return True
    return False
