from datetime import date, datetime, timedelta

from organizador.servicos.semana_servico import inicio_semana

FMT = "%Y-%m-%d %H:%M:%S"
PADROES = {"foco_min": 25, "pausa_curta_min": 5, "pausa_longa_min": 15, "sessoes_ate_longa": 4, "meta_diaria": 4}
LIMITES = {"foco_min": (1, 240), "pausa_curta_min": (1, 60), "pausa_longa_min": (1, 120),
           "sessoes_ate_longa": (2, 12), "meta_diaria": (1, 30)}
TIPOS = ("foco", "pausa_curta", "pausa_longa")
MODOS = ("pomodoro", "livre")
MAX_MANUAL_S = 24 * 3600
HEARTBEAT_S = 10  # intervalo mínimo entre "sinais de vida" gravados
MIN_PARCIAL_S = 60  # menos que isso não vale como sessão parcial: cancele
PERIODOS = {"hoje": "Hoje", "semana": "Esta semana", "7d": "Últimos 7 dias", "30d": "Últimos 30 dias", "tudo": "Todo o período"}
ESTADOS_HIST = {"concluida": "Concluída", "interrompida": "Interrompida", "cancelada": "Cancelada", "manual": "Registro manual"}
SEM_DISCIPLINA = 0  # valor de filtro que significa "tarefas/sessões sem disciplina"

# Disciplina EFETIVA de uma sessão: a ATUAL da tarefa (se corrigir a disciplina da tarefa, o tempo acompanha);
# se a tarefa foi apagada de vez, vale o nome gravado na sessão. Título/horários da sessão nunca são alterados.
_EF_ID = "CASE WHEN t.id IS NULL THEN s.disciplina_id ELSE t.disciplina_id END"
_EF_NOME = "CASE WHEN t.id IS NULL THEN s.disciplina_nome ELSE d.nome END"
# sessão cronometrada finalizada antes do fim (registro manual e cronômetro livre não são "interrompidos")
_PARCIAL = "s.concluida_naturalmente=0 AND s.origem='cronometro'"
_EXCL = "s.alvo='tarefa' AND (t.id IS NULL OR t.deleted_at IS NOT NULL)"
# Regra ÚNICA de "tempo estudado": sessão de foco encerrada que contou tempo (Pomodoro, cronômetro livre, finalizada antes
# do fim e registro manual). Fica de fora: pausas, canceladas/descartadas e sessões ainda em andamento ou pausadas.
VALIDO = "s.tipo='foco' AND s.estado='completed'"
# Origem exibida nas estatísticas e no histórico: manual > cronômetro livre > Pomodoro
ORIGEM = "CASE WHEN s.origem='manual' THEN 'manual' WHEN s.modo='livre' THEN 'livre' ELSE 'pomodoro' END"
_DE = "FROM sessao_foco s LEFT JOIN tarefa t ON t.id = s.tarefa_id LEFT JOIN disciplina d ON d.id = t.disciplina_id"


class FocoServico:
    """Sessões de foco. A contagem usa HORÁRIOS gravados no banco (não decrementos), então não depende da
    interface, sobrevive à troca de abas e pode ser recuperada após o fechamento do programa.

    Regras de produtividade:
      * 'sessão concluída' = o tempo planejado terminou (concluida_naturalmente=1) -> conta nas sessões e na meta;
      * finalizada antes do fim = 'parcial': o tempo conta como tempo focado, mas não como sessão concluída;
      * cancelada = não conta nada; pausas (curta/longa) nunca entram nas estatísticas."""

    def __init__(self, conn, tarefas, disciplinas, relogio=datetime.now, eventos=None):
        self.c, self.t, self.d, self.agora, self.ev = conn, tarefas, disciplinas, relogio, eventos

    def _emite(self, tipo, **d):
        if self.ev:
            self.ev.emitir("sessao_alterada", tipo=tipo, **d)

    # ---------- configuração e tarefa selecionada (tabela `configuracao`) ----------
    def _set(self, k, v):
        self.c.execute("INSERT INTO configuracao(chave, valor) VALUES(?, ?) "
                       "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", ("foco." + k, str(v)))

    def config(self) -> dict:
        cfg = dict(PADROES)
        for r in self.c.execute("SELECT chave, valor FROM configuracao WHERE chave LIKE 'foco.%'"):
            k = r["chave"][5:]
            if k in cfg:
                try:
                    cfg[k] = int(r["valor"])
                except (TypeError, ValueError):
                    pass
        return cfg

    def salvar_config(self, **kw):
        for k, v in kw.items():
            if k not in PADROES:
                raise ValueError(f"Configuração desconhecida: {k}")
            lo, hi = LIMITES[k]
            if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
                raise ValueError(f"{k} deve ser um número inteiro entre {lo} e {hi}.")
        for k, v in kw.items():
            self._set(k, v)
        self.c.commit()

    def modo(self) -> str:
        r = self.c.execute("SELECT valor FROM configuracao WHERE chave='foco.modo'").fetchone()
        return r[0] if r and r[0] in MODOS else "pomodoro"

    def definir_modo(self, modo):
        if modo not in MODOS:
            raise ValueError("Modo de estudo inválido.")
        if self._ativa_row():
            raise ValueError("Finalize ou cancele a sessão atual antes de trocar o modo.")
        self._set("modo", modo)
        self.c.commit()
        if self.ev:
            self.ev.emitir("tarefa_selecionada", id=None)

    def _valida(self, t):
        return t if t and not t["deleted_at"] and t["status"] != "cancelada" else None

    def selecionar(self, tarefa_id):
        if self._ativa_row():
            raise ValueError("Finalize ou cancele a sessão atual antes de trocar de tarefa.")
        if not self._valida(self.t.obter(tarefa_id)):
            raise ValueError("Tarefa indisponível.")
        self._set("tarefa_id", tarefa_id)
        self.c.execute("DELETE FROM configuracao WHERE chave='foco.disciplina_id'")  # alvo único: tarefa OU disciplina
        self.c.commit()
        if self.ev:
            self.ev.emitir("tarefa_selecionada", id=tarefa_id)

    def tarefa_selecionada(self):
        r = self.c.execute("SELECT valor FROM configuracao WHERE chave='foco.tarefa_id'").fetchone()
        return self._valida(self.t.obter(int(r[0]))) if r else None  # sempre o registro atual da tarefa

    def selecionar_disciplina(self, disciplina_id):
        """Estudo direto numa disciplina, sem tarefa (nada é criado: o tempo vai para a disciplina)."""
        if self._ativa_row():
            raise ValueError("Finalize ou cancele a sessão atual antes de trocar de disciplina.")
        if not self.d.obter(disciplina_id):
            raise ValueError("Disciplina indisponível.")
        self._set("disciplina_id", disciplina_id)
        self.c.execute("DELETE FROM configuracao WHERE chave='foco.tarefa_id'")
        self.c.commit()
        if self.ev:
            self.ev.emitir("tarefa_selecionada", id=None)

    def disciplina_selecionada(self):
        r = self.c.execute("SELECT valor FROM configuracao WHERE chave='foco.disciplina_id'").fetchone()
        return self.d.obter(int(r[0])) if r else None

    def selecao_invalida(self) -> bool:
        """True se havia uma tarefa/disciplina selecionada que não existe mais (excluída/cancelada)."""
        if self.c.execute("SELECT 1 FROM configuracao WHERE chave='foco.tarefa_id'").fetchone():
            return self.tarefa_selecionada() is None
        if self.c.execute("SELECT 1 FROM configuracao WHERE chave='foco.disciplina_id'").fetchone():
            return self.disciplina_selecionada() is None
        return False

    def limpar_selecao(self):
        self.c.execute("DELETE FROM configuracao WHERE chave IN ('foco.tarefa_id','foco.disciplina_id')")
        self.c.commit()

    def acumulado(self, tarefa_id) -> dict:
        """Sessões concluídas e tempo focado de uma tarefa, sempre recalculados do histórico."""
        r = self.c.execute("SELECT COALESCE(SUM(concluida_naturalmente), 0), COALESCE(SUM(tempo_focado_s), 0), "
                           "SUM(CASE WHEN concluida_naturalmente=0 AND origem='cronometro' THEN 1 ELSE 0 END) "
                           "FROM sessao_foco WHERE tarefa_id=? AND tipo='foco' AND estado='completed'",
                           (tarefa_id,)).fetchone()
        return {"sessoes": int(r[0]), "tempo_s": int(r[1]), "parciais": int(r[2] or 0)}

    def acumulados(self) -> dict:
        """{tarefa_id: {'sessoes','parciais','tempo_s'}} de todas as tarefas com tempo registrado (uma consulta)."""
        q = ("SELECT tarefa_id, SUM(concluida_naturalmente) AS n, "
             "SUM(CASE WHEN concluida_naturalmente=0 AND origem='cronometro' THEN 1 ELSE 0 END) AS parc, SUM(tempo_focado_s) AS t "
             "FROM sessao_foco WHERE tipo='foco' AND estado='completed' AND tarefa_id IS NOT NULL GROUP BY tarefa_id")
        return {r["tarefa_id"]: {"sessoes": int(r["n"]), "parciais": int(r["parc"] or 0), "tempo_s": int(r["t"])}
                for r in self.c.execute(q)}

    def tarefa_contexto(self, tarefa_id) -> dict:
        """Dados ATUAIS da tarefa + situação ('ok', 'concluida' ou 'excluida') + tempo acumulado."""
        t = self.t.obter(tarefa_id) if tarefa_id else None
        if not t or t["deleted_at"] or t["status"] == "cancelada":
            sit, t = "excluida", None
        else:
            sit = "concluida" if t["status"] == "concluida" else "ok"
        d = self.d.obter(t["disciplina_id"]) if t and t["disciplina_id"] else None
        return {"tarefa": t, "situacao": sit, "disciplina": d, **self.acumulado(tarefa_id if tarefa_id else -1)}

    # ---------- períodos e filtros ----------
    def periodo(self, chave, hoje=None):
        """(inicio, fim) em 'AAAA-MM-DD' (inclusivos) ou (None, None) para 'tudo'. '7d' e '30d' terminam hoje."""
        h = self._dia(hoje)
        if chave == "hoje":
            return h.isoformat(), h.isoformat()
        if chave == "semana":
            ini = inicio_semana(h)
            return ini.isoformat(), (ini + timedelta(days=6)).isoformat()
        if chave in ("7d", "30d"):
            return (h - timedelta(days=6 if chave == "7d" else 29)).isoformat(), h.isoformat()
        if chave == "tudo":
            return None, None
        raise ValueError("Período desconhecido.")

    @staticmethod
    def _cond(ini, fim, disciplina_id=None, tarefa_id=None):
        w, p = [], []
        if ini:
            w.append("s.data >= ?")
            p.append(ini)
        if fim:
            w.append("s.data <= ?")
            p.append(fim)
        if disciplina_id == SEM_DISCIPLINA:
            w.append(f"({_EF_ID}) IS NULL")
        elif disciplina_id is not None:
            w.append(f"({_EF_ID}) = ?")
            p.append(disciplina_id)
        if tarefa_id is not None:
            w.append("s.tarefa_id = ?")
            p.append(tarefa_id)
        return w, p

    @staticmethod
    def classificar(s) -> str:
        """'concluida' (tempo planejado cumprido), 'interrompida' (finalizada antes do fim) ou 'cancelada'."""
        if s["estado"] == "cancelled":
            return "cancelada"
        if s.get("origem") == "manual":
            return "manual"
        return "concluida" if s["concluida_naturalmente"] else "interrompida"

    # ---------- tempo por tarefa e por disciplina (sempre do histórico) ----------
    def tempo_por_tarefa_lista(self, limite=10, periodo="tudo", disciplina_id=None, hoje=None):
        """Uma linha por tarefa (título atual; se a tarefa foi apagada, o título gravado), do maior para o menor
        tempo. Só entra sessão de foco que contou tempo (concluída ou interrompida); canceladas e pausas, nunca."""
        ini, fim = self.periodo(periodo, hoje)
        w, p = self._cond(ini, fim, disciplina_id)
        q = (f"SELECT s.tarefa_id AS tarefa_id, MAX(COALESCE(t.titulo, s.tarefa_titulo)) AS titulo, "
             f"MAX({_EF_ID}) AS disciplina_id, MAX({_EF_NOME}) AS disciplina, "
             f"SUM(s.concluida_naturalmente) AS sessoes, SUM(CASE WHEN {_PARCIAL} THEN 1 ELSE 0 END) AS parciais, "
             f"SUM(CASE WHEN s.origem='manual' THEN 1 ELSE 0 END) AS manuais, "
             f"SUM(s.tempo_focado_s) AS tempo_s, MAX(s.inicio) AS ultima, "
             f"MAX(CASE WHEN {_EXCL} THEN 1 ELSE 0 END) AS excluida "
             f"{_DE} WHERE {VALIDO}" + "".join(" AND " + x for x in w) +
             " GROUP BY COALESCE(CAST(s.tarefa_id AS TEXT), s.tarefa_titulo) ORDER BY tempo_s DESC, titulo")
        if limite:
            q += " LIMIT ?"
            p.append(limite)
        out = []
        for r in self.c.execute(q, p):
            x = dict(r)
            x["disciplina"] = x["disciplina"] or "Sem disciplina"
            x["excluida"] = bool(x["excluida"])
            out.append(x)
        return out

    def _por_disc(self, ini, fim):
        w, p = self._cond(ini, fim)
        q = (f"SELECT {_EF_ID} AS did, COALESCE({_EF_NOME}, 'Sem disciplina') AS disciplina, "
             f"SUM(s.concluida_naturalmente) AS sessoes, SUM(CASE WHEN {_PARCIAL} THEN 1 ELSE 0 END) AS parciais, "
             f"SUM(CASE WHEN s.origem='manual' THEN 1 ELSE 0 END) AS manuais, "
             f"SUM(s.tempo_focado_s) AS tempo_s {_DE} WHERE {VALIDO}" +
             "".join(" AND " + x for x in w) + " GROUP BY did, disciplina ORDER BY tempo_s DESC, disciplina")
        out = []
        for r in self.c.execute(q, p):
            x = dict(r)
            x["disciplina_id"] = x.pop("did")
            out.append(x)
        return out

    def tempo_por_disciplina(self, periodo="tudo", hoje=None):
        """Tempo, sessões e % do total do período por disciplina ('Sem disciplina' incluída)."""
        ini, fim = self.periodo(periodo, hoje)
        itens = self._por_disc(ini, fim)
        total = sum(i["tempo_s"] for i in itens)
        for i in itens:
            i["percentual"] = round(100 * i["tempo_s"] / total) if total else 0
        return itens

    def por_disciplina(self, inicio, fim):
        """Compatível com a versão anterior: intervalo livre de datas, sem percentuais."""
        return [{"disciplina": i["disciplina"], "sessoes": i["sessoes"], "tempo_s": i["tempo_s"]}
                for i in self._por_disc(inicio, fim)]

    def tarefas_disponiveis(self, busca=None, incluir_concluidas=False, disciplina_id=None):
        ts = self.t.listar(busca=busca or None, abertas=not incluir_concluidas)
        ts = [t for t in ts if t["status"] != "cancelada"]
        if disciplina_id == SEM_DISCIPLINA:
            return [t for t in ts if not t["disciplina_id"]]
        if disciplina_id is not None:
            return [t for t in ts if t["disciplina_id"] == disciplina_id]
        return ts

    # ---------- estado da sessão ----------
    def _ativa_row(self):
        r = self.c.execute("SELECT * FROM sessao_foco WHERE estado IN ('running','paused')").fetchone()
        return dict(r) if r else None

    def _obter(self, id):
        r = self.c.execute("SELECT * FROM sessao_foco WHERE id=?", (id,)).fetchone()
        return dict(r) if r else None

    @staticmethod
    def _dt(s):
        return datetime.strptime(s, FMT)

    def _decorrido(self, r, agora):
        d = r["tempo_focado_s"]
        if r["estado"] == "running" and r["retomado_em"]:
            d += max(0, int((agora - self._dt(r["retomado_em"])).total_seconds()))
        return d

    def ativa(self):
        """Sessão em andamento/pausada (ou None = idle), com tempo decorrido e restante."""
        r = self._ativa_row()
        if not r:
            return None
        agora = self.agora()
        pausa = r["tempo_pausa_s"] + (max(0, int((agora - self._dt(r["pausado_em"])).total_seconds())) if r["pausado_em"] else 0)
        if r["modo"] == "livre":  # sem duração definida: conta para frente, nunca termina sozinho
            dec = self._decorrido(r, agora)
            return {**r, "decorrido_s": dec, "restante_s": None, "exibir_s": dec, "pausa_s": pausa}
        dec = min(self._decorrido(r, agora), r["duracao_planejada_s"])
        return {**r, "decorrido_s": dec, "restante_s": r["duracao_planejada_s"] - dec, "exibir_s": r["duracao_planejada_s"] - dec,
                "pausa_s": pausa}

    def _fechar(self, r, estado, fim, tempo, natural) -> bool:
        pausa = r["tempo_pausa_s"] + (max(0, int((fim - self._dt(r["pausado_em"])).total_seconds())) if r["pausado_em"] else 0)
        cur = self.c.execute("UPDATE sessao_foco SET estado=?, fim=?, tempo_focado_s=?, concluida_naturalmente=?, "
                             "retomado_em=NULL, pausado_em=NULL, tempo_pausa_s=? WHERE id=? AND estado IN ('running','paused')",
                             (estado, fim.strftime(FMT), tempo, int(natural), pausa, r["id"]))
        self.c.commit()
        return cur.rowcount == 1  # garante que cada sessão seja fechada (e registrada) uma única vez

    def iniciar(self, tipo="foco", tarefa_id=None, duracao_s=None, disciplina_id=None, modo=None) -> int:
        """Inicia uma sessão. Foco: alvo = tarefa informada, ou disciplina informada, ou a seleção atual (tarefa primeiro).
        Modo 'pomodoro' (regressivo, duração planejada) ou 'livre' (progressivo, sem duração); pausas são sempre pomodoro."""
        if tipo not in TIPOS:
            raise ValueError("Tipo de sessão inválido.")
        if self._ativa_row():
            raise ValueError("Já existe uma sessão ativa.")
        cfg, t, d, alvo = self.config(), None, None, "tarefa"
        modo = (modo or self.modo()) if tipo == "foco" else "pomodoro"
        if modo not in MODOS:
            raise ValueError("Modo de estudo inválido.")
        if tipo == "foco":
            if tarefa_id:
                t = self._valida(self.t.obter(tarefa_id))
            elif disciplina_id:
                d = self.d.obter(disciplina_id)
            else:
                t = self.tarefa_selecionada()
                d = None if t else self.disciplina_selecionada()
            if not t and not d:
                raise ValueError("Selecione uma tarefa ou disciplina para iniciar o foco.")
            alvo = "tarefa" if t else "disciplina"
            padrao = 0 if modo == "livre" else cfg["foco_min"] * 60
            titulo = t["titulo"] if t else f"Estudo: {d['nome']}"
            if t and t["disciplina_id"]:
                d = self.d.obter(t["disciplina_id"])
        else:
            padrao = cfg["pausa_curta_min" if tipo == "pausa_curta" else "pausa_longa_min"] * 60
            titulo = "Pausa curta" if tipo == "pausa_curta" else "Pausa longa"
        dur = 0 if modo == "livre" and tipo == "foco" else int(duracao_s or padrao)
        if dur < 0 or (dur == 0 and modo != "livre"):
            raise ValueError("Duração inválida.")
        agora = self.agora()
        s = agora.strftime(FMT)
        cur = self.c.execute(
            "INSERT INTO sessao_foco(tarefa_id, tarefa_titulo, disciplina_id, disciplina_nome, tipo, estado, data, inicio, "
            "duracao_planejada_s, retomado_em, ultimo_sinal, modo, origem, alvo) VALUES(?,?,?,?,?,'running',?,?,?,?,?,?,'cronometro',?)",
            (t["id"] if t else None, titulo, d["id"] if d else None, d["nome"] if d else None, tipo,
             agora.date().isoformat(), s, dur, s, s, modo, alvo))
        self.c.commit()
        self._emite("iniciada", id=cur.lastrowid)
        return cur.lastrowid

    def tick(self):
        """Chamar periodicamente (não depende de aba aberta). Conclui a sessão se o tempo acabou e grava o
        sinal de vida. Retorna a sessão concluída naquele instante, ou None."""
        r = self._ativa_row()
        if not r or r["estado"] != "running":
            return None
        agora = self.agora()
        if r["modo"] != "livre" and self._decorrido(r, agora) >= r["duracao_planejada_s"]:
            fim = self._dt(r["retomado_em"]) + timedelta(seconds=r["duracao_planejada_s"] - r["tempo_focado_s"])
            ok = self._fechar(r, "completed", fim, r["duracao_planejada_s"], True)
            if ok:
                self._emite("concluida", id=r["id"])
            return self._obter(r["id"]) if ok else None
        if not r["ultimo_sinal"] or (agora - self._dt(r["ultimo_sinal"])).total_seconds() >= HEARTBEAT_S:
            self.c.execute("UPDATE sessao_foco SET ultimo_sinal=? WHERE id=?", (agora.strftime(FMT), r["id"]))
            self.c.commit()
        return None

    def _exige(self, estado):
        r = self._ativa_row()
        if not r or r["estado"] not in estado:
            raise ValueError("Ação indisponível no estado atual da sessão.")
        return r

    def pausar(self):
        ev = self.tick()
        if ev:  # o tempo já tinha acabado: a sessão foi concluída
            return ev
        r = self._exige(("running",))
        agora = self.agora()
        self.c.execute("UPDATE sessao_foco SET estado='paused', tempo_focado_s=?, retomado_em=NULL, pausado_em=? "
                       "WHERE id=? AND estado='running'", (self._decorrido(r, agora), agora.strftime(FMT), r["id"]))
        self.c.commit()
        self._emite("pausada", id=r["id"])

    def retomar(self):
        r = self._exige(("paused",))
        agora = self.agora()
        s = agora.strftime(FMT)
        pausa = r["tempo_pausa_s"] + (max(0, int((agora - self._dt(r["pausado_em"])).total_seconds())) if r["pausado_em"] else 0)
        self.c.execute("UPDATE sessao_foco SET estado='running', retomado_em=?, ultimo_sinal=?, pausado_em=NULL, tempo_pausa_s=? "
                       "WHERE id=? AND estado='paused'", (s, s, pausa, r["id"]))
        self.c.commit()
        self._emite("retomada", id=r["id"])

    def reiniciar(self):
        """Zera a contagem da sessão atual (mesmo registro) e volta a executar."""
        r = self._exige(("running", "paused"))
        s = self.agora().strftime(FMT)
        self.c.execute("UPDATE sessao_foco SET estado='running', tempo_focado_s=0, tempo_pausa_s=0, pausado_em=NULL, retomado_em=?, ultimo_sinal=? "
                       "WHERE id=? AND estado IN ('running','paused')", (s, s, r["id"]))
        self.c.commit()
        self._emite("reiniciada", id=r["id"])

    def cancelar(self):
        r = self._exige(("running", "paused"))
        agora = self.agora()
        dec = self._decorrido(r, agora)
        self._fechar(r, "cancelled", agora, dec if r["modo"] == "livre" else min(dec, r["duracao_planejada_s"]), False)
        self._emite("cancelada", id=r["id"])

    def finalizar(self):
        """Encerra antes do fim: vira sessão 'parcial' (conta tempo, não conta como sessão concluída)."""
        ev = self.tick()
        if ev:
            return ev
        r = self._exige(("running", "paused"))
        agora = self.agora()
        livre = r["modo"] == "livre"
        dec = self._decorrido(r, agora) if livre else min(self._decorrido(r, agora), r["duracao_planejada_s"])
        if dec < MIN_PARCIAL_S:
            raise ValueError("Menos de 1 minuto estudado: descarte a sessão em vez de salvá-la.")
        self._fechar(r, "completed", agora, dec, livre)  # livre: o usuário decide o fim, conta como sessão completa
        self._emite("concluida", id=r["id"])
        return self._obter(r["id"])

    def recuperar(self):
        """Ao abrir o programa: sessão 'running' vira 'paused' contando só até o último sinal de vida.
        O tempo com o programa fechado nunca é somado."""
        r = self._ativa_row()
        if not r or r["estado"] != "running":
            return None
        extra = 0
        if r["ultimo_sinal"] and r["retomado_em"]:
            extra = max(0, int((self._dt(r["ultimo_sinal"]) - self._dt(r["retomado_em"])).total_seconds()))
        dec = r["tempo_focado_s"] + extra
        if r["modo"] != "livre" and dec >= r["duracao_planejada_s"]:
            self._fechar(r, "completed", self._dt(r["ultimo_sinal"]), r["duracao_planejada_s"], True)
        else:
            self.c.execute("UPDATE sessao_foco SET estado='paused', tempo_focado_s=?, retomado_em=NULL, pausado_em=? WHERE id=?",
                           (dec, r["ultimo_sinal"] or r["retomado_em"], r["id"]))
            self.c.commit()
        return self._obter(r["id"])

    def _pomodoros_hoje(self, hoje=None) -> int:
        r = self.c.execute("SELECT COALESCE(SUM(concluida_naturalmente), 0) FROM sessao_foco WHERE tipo='foco' AND estado='completed' "
                           "AND modo='pomodoro' AND origem='cronometro' AND data=?", (self._dia(hoje).isoformat(),)).fetchone()
        return int(r[0])

    def ciclo(self, hoje=None) -> dict:
        """Posição no ciclo do Pomodoro: 'Sessão {atual} de {total}'. Conta só pomodoros concluídos hoje."""
        n, total = self._pomodoros_hoje(hoje), self.config()["sessoes_ate_longa"]
        return {"atual": n % total + 1, "total": total, "feitas": n % total, "pomodoros_hoje": n}

    def sugerir_pausa(self, hoje=None) -> str:
        n = self._pomodoros_hoje(hoje)
        return "pausa_longa" if n and n % self.config()["sessoes_ate_longa"] == 0 else "pausa_curta"

    # ---------- registro manual ----------
    def _validar_manual(self, tarefa_id, disciplina_id, data, inicio, fim, duracao_s, observacoes, ignorar_id=None,
                        tarefa_atual=None):
        """Validações do registro manual (as mesmas no cadastro e na correção). Devolve os valores prontos para gravar.
        `tarefa_atual`: na correção, a tarefa já vinculada continua aceita mesmo se hoje estiver concluída/na lixeira."""
        if bool(tarefa_id) == bool(disciplina_id):
            raise ValueError("Escolha uma tarefa OU uma disciplina.")
        t = None
        if tarefa_id:
            t = self.t.obter(tarefa_id) if tarefa_id == tarefa_atual else self._valida(self.t.obter(tarefa_id))
            if not t:
                raise ValueError("Tarefa indisponível.")
        d = self.d.obter(t["disciplina_id"]) if t and t["disciplina_id"] else (self.d.obter(disciplina_id) if disciplina_id else None)
        if disciplina_id and not d:
            raise ValueError("Disciplina inexistente.")
        try:
            dia = date.fromisoformat(data or self._dia(None).isoformat())
        except (TypeError, ValueError):
            raise ValueError("Data inválida.")
        if dia > self.agora().date():
            raise ValueError("A data do estudo não pode estar no futuro.")
        ini_s = fim_s = None
        if inicio or fim:
            if not (inicio and fim):
                raise ValueError("Informe o início E o término (ou apenas a duração).")
            try:
                i = datetime.strptime(f"{dia} {inicio}", "%Y-%m-%d %H:%M")
                f = datetime.strptime(f"{dia} {fim}", "%Y-%m-%d %H:%M")
            except ValueError:
                raise ValueError("Horário inválido (use HH:MM).")
            if f <= i:
                raise ValueError("O término deve ser posterior ao início.")
            duracao_s = int((f - i).total_seconds())
            ini_s, fim_s = i.strftime(FMT), f.strftime(FMT)
        if not isinstance(duracao_s, int) or isinstance(duracao_s, bool) or duracao_s <= 0:
            raise ValueError("A duração deve ser maior que zero.")
        if duracao_s > MAX_MANUAL_S:
            raise ValueError("A duração não pode passar de 24 horas.")
        ini_s = ini_s or f"{dia} 00:00:00"
        obs = (observacoes or "").strip() or None
        titulo = t["titulo"] if t else f"Estudo: {d['nome']}"
        if self.c.execute("SELECT 1 FROM sessao_foco WHERE origem='manual' AND tarefa_id IS ? AND disciplina_id IS ? AND inicio=? AND "
                          "tempo_focado_s=? AND observacoes IS ? AND tarefa_titulo=? AND id IS NOT ?",
                          (t["id"] if t else None, d["id"] if d else None, ini_s, duracao_s, obs, titulo, ignorar_id)).fetchone():
            raise ValueError("Já existe um registro manual idêntico (mesmo alvo, data, horário e duração).")
        return {"tarefa_id": t["id"] if t else None, "tarefa_titulo": titulo, "disciplina_id": d["id"] if d else None,
                "disciplina_nome": d["nome"] if d else None, "data": dia.isoformat(), "inicio": ini_s, "fim": fim_s,
                "duracao_planejada_s": duracao_s, "tempo_focado_s": duracao_s, "alvo": "tarefa" if t else "disciplina",
                "observacoes": obs}

    def registrar_manual(self, tarefa_id=None, disciplina_id=None, data=None, inicio=None, fim=None, duracao_s=None,
                         observacoes=None) -> int:
        """Estudo feito fora do cronômetro. Entra no MESMO histórico (origem='manual'). Com início e término, a duração é
        calculada; sem eles, vale a duração informada (o horário fica desconhecido: início 00:00, sem término)."""
        v = self._validar_manual(tarefa_id, disciplina_id, data, inicio, fim, duracao_s, observacoes)
        cols = list(v)
        cur = self.c.execute(
            f"INSERT INTO sessao_foco({', '.join(cols)}, tipo, estado, concluida_naturalmente, modo, origem) "
            f"VALUES({', '.join('?' * len(cols))}, 'foco', 'completed', 0, 'manual', 'manual')", [v[k] for k in cols])
        self.c.commit()
        self._emite("manual", id=cur.lastrowid)
        return cur.lastrowid

    def atualizar_manual(self, sessao_id, tarefa_id=None, disciplina_id=None, data=None, inicio=None, fim=None, duracao_s=None,
                         observacoes=None):
        """Corrige um registro MANUAL existente (mesmas validações do cadastro; o id é mantido). Sessões cronometradas
        não podem ser editadas: os horários e tempos delas são o que o cronômetro mediu."""
        r = self._obter(sessao_id)
        if not r:
            raise ValueError("Registro inexistente.")
        if r["origem"] != "manual":
            raise ValueError("Só registros manuais podem ser corrigidos; sessões cronometradas mantêm o tempo medido.")
        v = self._validar_manual(tarefa_id, disciplina_id, data, inicio, fim, duracao_s, observacoes, ignorar_id=sessao_id,
                                 tarefa_atual=r["tarefa_id"])
        self.c.execute(f"UPDATE sessao_foco SET {', '.join(k + '=?' for k in v)} WHERE id=? AND origem='manual'",
                       [*v.values(), sessao_id])
        self.c.commit()
        self._emite("manual_editado", id=sessao_id)

    # ---------- apoio à seleção ----------
    def recentes(self, limite=8):
        """Últimos alvos estudados (tarefas e disciplinas), do mais recente ao mais antigo, só os que ainda existem."""
        q = ("SELECT alvo, tarefa_id, disciplina_id, MAX(inicio) AS ult FROM sessao_foco WHERE tipo='foco' "
             "GROUP BY alvo, COALESCE(tarefa_id, -disciplina_id) ORDER BY ult DESC LIMIT ?")
        out = []
        for r in self.c.execute(q, (limite * 3,)):
            if r["alvo"] == "tarefa" and r["tarefa_id"]:
                t = self._valida(self.t.obter(r["tarefa_id"]))
                if t:
                    out.append({"alvo": "tarefa", "tarefa": t})
            elif r["alvo"] == "disciplina" and r["disciplina_id"]:
                d = self.d.obter(r["disciplina_id"])
                if d:
                    out.append({"alvo": "disciplina", "disciplina": d})
        return out[:limite]

    def tempo_disciplina(self, disciplina_id) -> dict:
        """Tempo total já estudado numa disciplina (tarefas dela + estudo direto), do histórico real."""
        x = next((i for i in self._por_disc(None, None) if i["disciplina_id"] == disciplina_id), None)
        return {"tempo_s": x["tempo_s"] if x else 0, "sessoes": x["sessoes"] if x else 0}

    # ---------- estatísticas (sempre recalculadas do histórico) ----------
    def _dia(self, hoje):
        return date.fromisoformat(hoje) if hoje else self.agora().date()

    def serie_semana(self, ref=None):
        """Dados do gráfico: por dia (seg a dom), sessões concluídas e tempo focado em segundos."""
        ini = inicio_semana(self._dia(ref))
        dias = [(ini + timedelta(days=i)).isoformat() for i in range(7)]
        q = ("SELECT data, SUM(concluida_naturalmente) AS s, SUM(tempo_focado_s) AS t FROM sessao_foco "
             "WHERE tipo='foco' AND estado='completed' AND data BETWEEN ? AND ? GROUP BY data")
        dados = {r["data"]: r for r in self.c.execute(q, (dias[0], dias[6]))}
        return [{"data": d, "sessoes": int(dados[d]["s"]) if d in dados else 0,
                 "tempo_s": int(dados[d]["t"]) if d in dados else 0} for d in dias]

    def resumo(self, hoje=None) -> dict:
        h = self._dia(hoje)
        serie = self.serie_semana(h.isoformat())
        dia = next(d for d in serie if d["data"] == h.isoformat())
        meta = self.config()["meta_diaria"]
        return {"sessoes_hoje": dia["sessoes"], "tempo_hoje_s": dia["tempo_s"],
                "sessoes_semana": sum(d["sessoes"] for d in serie), "tempo_semana_s": sum(d["tempo_s"] for d in serie),
                "meta_diaria": meta, "progresso_meta": min(100, round(100 * dia["sessoes"] / meta)), "serie": serie}

    def tempo_por_tarefa(self, tarefa_id) -> int:
        r = self.c.execute("SELECT COALESCE(SUM(tempo_focado_s), 0) FROM sessao_foco "
                           "WHERE tarefa_id=? AND tipo='foco' AND estado='completed'", (tarefa_id,)).fetchone()
        return int(r[0])

    _SEL_HIST = ("SELECT s.*, COALESCE(t.titulo, s.tarefa_titulo) AS titulo_atual, "
                 f"{_EF_ID} AS disciplina_atual_id, COALESCE({_EF_NOME}, 'Sem disciplina') AS disciplina_atual, "
                 f"({_EXCL}) AS tarefa_excluida {_DE}")

    def _hist_row(self, r):
        x = dict(r)
        x["tarefa_excluida"] = bool(x["tarefa_excluida"])
        x["situacao"] = self.classificar(x)
        return x

    def historico(self, limite=50, disciplina_id=None, tarefa_id=None, periodo="tudo", hoje=None, situacao=None):
        """Sessões de foco encerradas (concluídas, interrompidas e canceladas), mais recentes primeiro. As colunas
        gravadas (tarefa_titulo, disciplina_nome, horários) ficam como foram; 'titulo_atual'/'disciplina_atual'
        trazem o estado corrente da tarefa e são a base dos totais."""
        ini, fim = self.periodo(periodo, hoje)
        w, p = self._cond(ini, fim, disciplina_id, tarefa_id)
        w = ["s.tipo='foco'", "s.estado IN ('completed','cancelled')"] + w
        if situacao == "cancelada":
            w.append("s.estado='cancelled'")
        elif situacao == "concluida":
            w.append("s.estado='completed' AND s.concluida_naturalmente=1")
        elif situacao == "interrompida":
            w.append(f"s.estado='completed' AND {_PARCIAL}")
        elif situacao == "manual":
            w.append("s.estado='completed' AND s.origem='manual'")
        elif situacao is not None:
            raise ValueError("Situação desconhecida.")
        q = f"{self._SEL_HIST} WHERE {' AND '.join(w)} ORDER BY s.inicio DESC, s.id DESC"
        if limite:
            q += " LIMIT ?"
            p.append(limite)
        return [self._hist_row(r) for r in self.c.execute(q, p)]

    def obter_sessao(self, sessao_id):
        r = self.c.execute(f"{self._SEL_HIST} WHERE s.id=?", (sessao_id,)).fetchone()
        return self._hist_row(r) if r else None

    def tarefas_com_historico(self):
        """[(tarefa_id, título)] das tarefas que têm sessões registradas, para o filtro do histórico."""
        return [(x["tarefa_id"], x["titulo"]) for x in self.tempo_por_tarefa_lista(None)
                if x["tarefa_id"] is not None]
