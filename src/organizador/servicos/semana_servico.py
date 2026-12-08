from datetime import date, timedelta

from organizador.utilitarios.datas import hoje as hoje_iso

ABERTAS = ("a_fazer", "em_andamento")
LIMITES_PARADA = {"a_fazer": 3, "em_andamento": 5}  # dias no mesmo status até avisar (ajustável)
LIMITES_CARGA = (3, 5)  # menos de 3 tarefas no dia = baixa; menos de 5 = média; 5 ou mais = alta
PRIO = {"alta": 0, "media": 1, "baixa": 2}


def inicio_semana(d: date) -> date:
    return d - timedelta(days=d.weekday())  # segunda-feira


def nivel_carga(n: int) -> str:
    return "baixa" if n < LIMITES_CARGA[0] else "media" if n < LIMITES_CARGA[1] else "alta"


class SemanaServico:
    """Consultas semanais sobre a MESMA tabela de tarefas (nada é copiado)."""

    def __init__(self, repo):
        self.r = repo

    def semana(self, ref=None, hoje=None) -> dict:
        hoje = hoje or hoje_iso()
        h = date.fromisoformat(hoje)
        ini = inicio_semana(ref or h)
        fim = ini + timedelta(days=6)
        ts = [t for t in self.r.listar(prazo_de=ini.isoformat(), prazo_ate=fim.isoformat())
              if t["status"] != "cancelada"]
        dias = []
        for i in range(7):
            d = (ini + timedelta(days=i)).isoformat()
            lst = sorted((t for t in ts if t["prazo"] == d), key=lambda t: (t["hora"] or "99:99", t["id"]))
            dias.append({"data": d, "tarefas": lst, "total": len(lst), "carga": nivel_carga(len(lst)),
                         "concluidas": sum(t["status"] == "concluida" for t in lst)})
        total = len(ts)
        conc = sum(t["status"] == "concluida" for t in ts)
        prazos = sorted((t for t in ts if t["status"] in ABERTAS and t["prazo"] >= hoje),
                        key=lambda t: (t["prazo"], t["hora"] or "99:99", PRIO[t["prioridade"]]))
        return {"inicio": ini.isoformat(), "fim": fim.isoformat(), "dias": dias, "total": total,
                "concluidas": conc, "pendentes": total - conc,
                "atrasadas": sum(t["prazo"] < hoje and t["status"] in ABERTAS for t in ts),
                "progresso": round(100 * conc / total) if total else 0,
                "prazos": [{**t, "dias": (date.fromisoformat(t["prazo"]) - h).days} for t in prazos]}

    def proximos_prazos(self, hoje=None, limite=5):
        return self.r.listar(abertas=True, prazo_de=hoje or hoje_iso())[:limite]

    def paradas(self, hoje=None):
        """Tarefas abertas há muito tempo no mesmo status (conta desde a última mudança de status)."""
        h = date.fromisoformat(hoje or hoje_iso())
        out = []
        for t in self.r.listar(abertas=True):
            desde = t["status_desde"] or t["atualizado_em"] or t["criado_em"]
            dias = (h - date.fromisoformat(desde[:10])).days
            if dias >= LIMITES_PARADA.get(t["status"], 10 ** 6):
                out.append({**t, "dias_status": dias})
        return sorted(out, key=lambda t: (-t["dias_status"], PRIO[t["prioridade"]]))

    def pendencias_anteriores(self, hoje=None, ordem="prioridade"):
        """Tarefas abertas com prazo anterior à semana atual (não somem quando a semana muda)."""
        h = date.fromisoformat(hoje or hoje_iso())
        limite = (inicio_semana(h) - timedelta(days=1)).isoformat()
        ts = [{**t, "atraso": (h - date.fromisoformat(t["prazo"])).days}
              for t in self.r.listar(abertas=True, prazo_ate=limite)]
        chave = (lambda t: (PRIO[t["prioridade"]], -t["atraso"])) if ordem == "prioridade" \
            else (lambda t: (-t["atraso"], PRIO[t["prioridade"]]))
        return sorted(ts, key=chave)
