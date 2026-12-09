"""Backend em memória com o mesmo contrato do Supabase: usado nos testes e para desenvolver as telas sem internet.
Imita as regras do servidor que importam para o app (confirmação de e-mail, senha incorreta, token expirado)."""
import itertools
import re
import secrets
import time
from datetime import datetime, timedelta, timezone

from organizador.grupo.backend.base import (CONVITE_INVALIDO, Atividade, Convite, ErroCredenciais, ErroDados,
                                            ErroEmailNaoConfirmado, ErroRede, ErroSessaoExpirada, Denuncia, Membro, Perfil,
                                            Permissoes, ResultadoCadastro, Sala, Sessao)

ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
ORDEM_PAPEL = {"dono": 0, "moderador": 1, "membro": 2}


class BackendFalso:
    def __init__(self, exige_confirmacao=True, relogio=time.time, validade=3600):
        self.exige_confirmacao, self._agora, self.validade = exige_confirmacao, relogio, validade
        self.usuarios = {}  # email -> dict(id, senha, nome, confirmado)
        self.refresh = {}  # refresh_token -> email
        self.offline = False
        self.chamadas = []
        self._n = itertools.count(1)
        self.salas, self.membros_, self.convites_, self.perms, self.atividades, self.denuncias_ = {}, {}, {}, {}, [], []

    def _checa(self, nome):
        self.chamadas.append(nome)
        if self.offline:
            raise ErroRede()

    def _nova(self, email):
        n = next(self._n)
        rt = f"rt-{n}"
        self.refresh[rt] = email
        u = self.usuarios[email]
        return Sessao(f"at-{n}", rt, self._agora() + self.validade, u["id"], email)

    def confirmar(self, email):  # simula o clique no link do e-mail
        self.usuarios[email]["confirmado"] = True

    def cadastrar(self, email, senha, nome):
        self._checa("cadastrar")
        if email in self.usuarios:  # o Supabase não revela se o e-mail existe quando há confirmação
            return ResultadoCadastro(None)
        self.usuarios[email] = dict(id=f"u{len(self.usuarios) + 1}", senha=senha, nome=nome or "Estudante",
                                    confirmado=not self.exige_confirmacao)
        return ResultadoCadastro(None if self.exige_confirmacao else self._nova(email))

    def entrar(self, email, senha):
        self._checa("entrar")
        u = self.usuarios.get(email)
        if not u or u["senha"] != senha:
            raise ErroCredenciais()
        if not u["confirmado"]:
            raise ErroEmailNaoConfirmado()
        return self._nova(email)

    def renovar(self, refresh_token):
        self._checa("renovar")
        email = self.refresh.pop(refresh_token, None)  # cada token de renovação vale uma vez
        if email is None or email not in self.usuarios:
            raise ErroSessaoExpirada()
        return self._nova(email)

    def _dono(self, sessao):
        if sessao.expira_em <= self._agora():
            raise ErroSessaoExpirada()
        return self.usuarios[sessao.email]

    def sair(self, sessao):
        self._checa("sair")
        self.refresh = {k: v for k, v in self.refresh.items() if v != sessao.email}

    def reenviar_confirmacao(self, email):
        self._checa("reenviar_confirmacao")

    def recuperar_senha(self, email):
        self._checa("recuperar_senha")

    def perfil(self, sessao):
        self._checa("perfil")
        u = self._dono(sessao)
        return Perfil(u["id"], u["nome"])

    def atualizar_nome(self, sessao, nome):
        self._checa("atualizar_nome")
        u = self._dono(sessao)
        u["nome"] = nome
        return Perfil(u["id"], nome)

    def excluir_conta(self, sessao):
        self._checa("excluir_conta")
        u = self._dono(sessao)
        for sid in [k for k, v in self.salas.items() if v["dono"] == u["id"]]:
            self._apagar_sala(sid)
        for chave in [k for k in self.membros_ if k[1] == u["id"]]:
            self.membros_.pop(chave)
            self.perms.pop(chave, None)
        del self.usuarios[sessao.email]
        self.sair(sessao)

    # ---------- salas: as mesmas regras de servidor/supabase/migrations/0002_salas.sql ----------
    def _agora_dt(self):
        return datetime.fromtimestamp(self._agora(), timezone.utc)

    def _eu(self, sessao, nome):
        self._checa(nome)
        return self._dono(sessao)["id"]

    def _papel(self, sala, eu, permitidos=("dono", "moderador", "membro")):
        p = self.membros_.get((sala, eu))
        if p is None:
            raise ErroDados("Sala não encontrada.")
        if p not in permitidos:
            raise ErroDados("Você não tem permissão para fazer isso nesta sala.")
        return p

    def _registrar(self, sala, tipo, ator, alvo=None, detalhe=""):
        self.atividades.append(dict(sala=sala, tipo=tipo, ator=ator, alvo=alvo, detalhe=detalhe,
                                    em=self._agora_dt(), n=len(self.atividades)))

    def _nome(self, uid):
        return next((u["nome"] for u in self.usuarios.values() if u["id"] == uid), None)

    @staticmethod
    def _validar(nome, descricao, icone, cor):
        if not 1 <= len((nome or "").strip()) <= 60:
            raise ErroDados("O nome da sala precisa ter de 1 a 60 caracteres.")
        if len(descricao or "") > 200:
            raise ErroDados("A descrição pode ter no máximo 200 caracteres.")
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", cor or ""):
            raise ErroDados("Cor inválida.")
        if not 1 <= len(icone or "") <= 30:
            raise ErroDados("Ícone inválido.")

    def _apagar_sala(self, sala):
        self.salas.pop(sala, None)
        for k in [k for k in self.membros_ if k[0] == sala]:
            self.membros_.pop(k)
            self.perms.pop(k, None)
        self.convites_ = {k: v for k, v in self.convites_.items() if v["sala"] != sala}
        self.atividades = [a for a in self.atividades if a["sala"] != sala]

    def _qtd(self, uid):
        return sum(1 for k in self.membros_ if k[1] == uid)

    def _entrar(self, sala, uid, papel):
        self.membros_[(sala, uid)] = papel
        self.perms[(sala, uid)] = Permissoes()

    def minhas_salas(self, sessao):
        eu = self._eu(sessao, "minhas_salas")
        out = []
        for (sid, uid), papel in self.membros_.items():
            if uid == eu:
                d = self.salas[sid]
                out.append(Sala(sid, d["nome"], d["descricao"], d["icone"], d["cor"], papel,
                                sum(1 for k in self.membros_ if k[0] == sid), d["criada"], d["arquivada"]))
        return sorted(out, key=lambda x: (x.arquivada, x.nome))

    def criar_sala(self, sessao, nome, descricao, icone, cor):
        eu = self._eu(sessao, "criar_sala")
        self._validar(nome, descricao, icone, cor)
        if self._qtd(eu) >= 10:
            raise ErroDados("Você já está em 10 salas, o limite atual. Saia de uma para criar outra.")
        sid = f"s{next(self._n)}"
        self.salas[sid] = dict(nome=nome.strip(), descricao=(descricao or "").strip(), icone=icone, cor=cor, dono=eu,
                               criada=self._agora_dt(), arquivada=None)
        self._entrar(sid, eu, "dono")
        self._registrar(sid, "sala_criada", eu)
        return sid

    def editar_sala(self, sessao, sala, nome, descricao, icone, cor):
        eu = self._eu(sessao, "editar_sala")
        self._papel(sala, eu, ("dono",))
        self._validar(nome, descricao, icone, cor)
        self.salas[sala].update(nome=nome.strip(), descricao=(descricao or "").strip(), icone=icone, cor=cor)
        self._registrar(sala, "sala_editada", eu)

    def arquivar_sala(self, sessao, sala, arquivar):
        eu = self._eu(sessao, "arquivar_sala")
        self._papel(sala, eu, ("dono",))
        self.salas[sala]["arquivada"] = self._agora_dt() if arquivar else None
        if arquivar:
            for c in self.convites_.values():
                if c["sala"] == sala and c["revogado"] is None:
                    c["revogado"] = self._agora_dt()
        self._registrar(sala, "sala_arquivada" if arquivar else "sala_reativada", eu)

    def excluir_sala(self, sessao, sala):
        eu = self._eu(sessao, "excluir_sala")
        self._papel(sala, eu, ("dono",))
        self._apagar_sala(sala)

    def gerar_convite(self, sessao, sala, validade_dias, usos_max):
        eu = self._eu(sessao, "gerar_convite")
        self._papel(sala, eu, ("dono", "moderador"))
        if self.salas[sala]["arquivada"] is not None:
            raise ErroDados("Esta sala está arquivada; reative-a para convidar pessoas.")
        if not 1 <= validade_dias <= 30:
            raise ErroDados("A validade precisa ser de 1 a 30 dias.")
        if not 1 <= usos_max <= 50:
            raise ErroDados("O número de usos precisa ser de 1 a 50.")
        codigo = "".join(secrets.choice(ALFABETO) for _ in range(10))
        cid = f"c{next(self._n)}"
        self.convites_[cid] = dict(sala=sala, codigo=codigo, criado=self._agora_dt(),
                                   expira=self._agora_dt() + timedelta(days=validade_dias), usos_max=usos_max,
                                   usos=0, revogado=None)
        self._registrar(sala, "convite_criado", eu)
        return f"{codigo[:5]}-{codigo[5:]}"

    def convites(self, sessao, sala):
        eu = self._eu(sessao, "convites")
        if self.membros_.get((sala, eu)) not in ("dono", "moderador"):
            return []  # como a RLS: quem não administra não vê convites
        return [Convite(k, c["criado"], c["expira"], c["usos_max"], c["usos"], c["revogado"])
                for k, c in sorted(self.convites_.items(), key=lambda kv: kv[1]["criado"], reverse=True)
                if c["sala"] == sala]

    def revogar_convite(self, sessao, convite):
        eu = self._eu(sessao, "revogar_convite")
        c = self.convites_.get(convite)
        if c is None:
            raise ErroDados("Convite não encontrado.")
        self._papel(c["sala"], eu, ("dono", "moderador"))
        c["revogado"] = c["revogado"] or self._agora_dt()
        self._registrar(c["sala"], "convite_revogado", eu)

    def entrar_por_convite(self, sessao, codigo):
        eu = self._eu(sessao, "entrar_por_convite")
        limpo = re.sub(r"[^A-Za-z0-9]", "", codigo or "").upper()
        c = next((c for c in self.convites_.values() if c["codigo"] == limpo), None)
        if c is None or c["revogado"] or c["expira"] <= self._agora_dt() or c["usos"] >= c["usos_max"]:
            raise ErroDados(CONVITE_INVALIDO)
        if (c["sala"], eu) in self.membros_:
            return c["sala"]
        if self._qtd(eu) >= 10:
            raise ErroDados("Você já está em 10 salas, o limite atual. Saia de uma para entrar nesta.")
        if sum(1 for k in self.membros_ if k[0] == c["sala"]) >= 50:
            raise ErroDados("Esta sala está cheia (50 membros).")
        self._entrar(c["sala"], eu, "membro")
        c["usos"] += 1
        self._registrar(c["sala"], "entrou", eu)
        return c["sala"]

    def sair_da_sala(self, sessao, sala):
        eu = self._eu(sessao, "sair_da_sala")
        p = self._papel(sala, eu)
        if p == "dono":
            if sum(1 for k in self.membros_ if k[0] == sala) > 1:
                raise ErroDados("Você é o dono. Transfira a sala para outro membro antes de sair, ou exclua a sala.")
            self._apagar_sala(sala)
            return
        self.membros_.pop((sala, eu))
        self.perms.pop((sala, eu), None)
        self._registrar(sala, "saiu", eu)

    def membros(self, sessao, sala):
        eu = self._eu(sessao, "membros")
        self._papel(sala, eu)
        out = [Membro(uid, self._nome(uid) or "Estudante", "#22BDF2", "estudante", papel, None, uid == eu)
               for (sid, uid), papel in self.membros_.items() if sid == sala]
        return sorted(out, key=lambda m: (ORDEM_PAPEL[m.papel], m.nome))

    def remover_membro(self, sessao, sala, usuario):
        eu = self._eu(sessao, "remover_membro")
        meu = self._papel(sala, eu, ("dono", "moderador"))
        dele = self.membros_.get((sala, usuario))
        if dele is None:
            raise ErroDados("Essa pessoa não é membro da sala.")
        if usuario == eu:
            raise ErroDados("Para sair, use Sair da sala.")
        if dele == "dono" or (meu == "moderador" and dele == "moderador"):
            raise ErroDados("Você não tem permissão para remover essa pessoa.")
        self.membros_.pop((sala, usuario))
        self.perms.pop((sala, usuario), None)
        self._registrar(sala, "removido", eu, usuario)

    def definir_papel(self, sessao, sala, usuario, papel):
        eu = self._eu(sessao, "definir_papel")
        self._papel(sala, eu, ("dono",))
        if papel not in ("moderador", "membro"):
            raise ErroDados("Papel inválido.")
        if usuario == eu:
            raise ErroDados("O dono não muda o próprio papel; use Transferir sala.")
        if (sala, usuario) not in self.membros_:
            raise ErroDados("Essa pessoa não é membro da sala.")
        self.membros_[(sala, usuario)] = papel
        self._registrar(sala, "papel_alterado", eu, usuario, papel)

    def transferir_sala(self, sessao, sala, novo_dono):
        eu = self._eu(sessao, "transferir_sala")
        self._papel(sala, eu, ("dono",))
        if novo_dono == eu:
            raise ErroDados("Você já é o dono.")
        if (sala, novo_dono) not in self.membros_:
            raise ErroDados("Essa pessoa não é membro da sala.")
        self.membros_[(sala, eu)] = "moderador"
        self.membros_[(sala, novo_dono)] = "dono"
        self.salas[sala]["dono"] = novo_dono
        self._registrar(sala, "dono_transferido", eu, novo_dono)

    def denunciar(self, sessao, sala, usuario, motivo):
        eu = self._eu(sessao, "denunciar")
        self._papel(sala, eu)
        if usuario == eu:
            raise ErroDados("Você não pode denunciar a si mesmo.")
        if (sala, usuario) not in self.membros_:
            raise ErroDados("Essa pessoa não é membro da sala.")
        if not 5 <= len((motivo or "").strip()) <= 500:
            raise ErroDados("Descreva o motivo em 5 a 500 caracteres.")
        self.denuncias_.append(dict(sala=sala, de=eu, contra=usuario, motivo=motivo.strip()))

    def historico(self, sessao, sala, limite=50):
        eu = self._eu(sessao, "historico")
        self._papel(sala, eu)
        lista = sorted((a for a in self.atividades if a["sala"] == sala), key=lambda a: (a["em"], a["n"]),
                       reverse=True)[:limite]
        return [Atividade(a["tipo"], self._nome(a["ator"]) or "Alguém que saiu",
                          self._nome(a["alvo"]) if a["alvo"] else None, a["detalhe"], a["em"]) for a in lista]

    def denuncias(self, sessao, sala):
        eu = self._eu(sessao, "denuncias")
        if self.membros_.get((sala, eu)) != "dono":
            return []  # como a RLS: só o dono da sala lê
        return [Denuncia(None, d["de"], d["contra"], d["motivo"]) for d in reversed(self.denuncias_)
                if d["sala"] == sala]

    def permissoes(self, sessao, sala):
        eu = self._eu(sessao, "permissoes")
        p = self.perms.get((sala, eu))
        if p is None:
            raise ErroDados("Você não é membro desta sala.")
        return Permissoes(**p.como_dict())

    def salvar_permissoes(self, sessao, sala, p):
        eu = self._eu(sessao, "salvar_permissoes")
        if (sala, eu) not in self.perms:
            raise ErroDados("Você não é membro desta sala.")
        self.perms[(sala, eu)] = Permissoes(**p.como_dict())
        return Permissoes(**p.como_dict())
