from datetime import date

from organizador.utilitarios.datas import hoje as hoje_iso


class InicioServico:
    """Consulta da tela Início: compõe os serviços existentes, sem guardar nem duplicar dados."""

    def __init__(self, tarefas, semana, disciplinas):
        self.t, self.s, self.d = tarefas, semana, disciplinas

    def dados(self, hoje=None, limite_hoje=6, limite_prazos=5) -> dict:
        hoje = hoje or hoje_iso()
        h = date.fromisoformat(hoje)
        r = self.t.resumo(hoje)
        abertas = self.t.listar(abertas=True)
        # prioridade: atrasadas de alta prioridade, hoje (por horário), demais atrasadas, em andamento
        hoje_ord = sorted(r["hoje"], key=lambda t: t["hora"] or "99:99")
        alta = [t for t in r["atrasadas"] if t["prioridade"] == "alta"]
        ordem, vistos = [], set()
        for t in alta + hoje_ord + r["atrasadas"] + r["em_andamento"]:
            if t["id"] not in vistos:
                vistos.add(t["id"])
                ordem.append(t)
        com_prazo = [t for t in abertas if t["prazo"] and t["prazo"] >= hoje]  # já vem ordenado por prazo
        futuros = [{**t, "dias": (date.fromisoformat(t["prazo"]) - h).days} for t in com_prazo if t["prazo"] > hoje]
        return {"abertas": len(abertas), "atrasadas": len(r["atrasadas"]), "concluidas_7d": r["concluidas_semana"],
                "proximo": com_prazo[0] if com_prazo else None,
                "hoje": ordem[:limite_hoje], "hoje_total": len(ordem),
                "prazos": futuros[:limite_prazos], "prazos_total": len(futuros),
                "semana": self.s.semana(h, hoje),
                "disciplinas": [d for d in self.d.listar() if not d["arquivada"]]}
