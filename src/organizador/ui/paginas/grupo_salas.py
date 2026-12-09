"""Vistas das salas do Estudos em Grupo: a lista (cartões) e uma sala (membros, convites, histórico).
Só mostram dados e emitem sinais; a página (grupo.py) fala com o servidor em segundo plano e devolve os dados aqui."""
from datetime import datetime, timezone

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QMenu, QPushButton, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from organizador.grupo.salas import descrever
from organizador.ui.componentes.base import CartaoCor, Pilula, QuadroIcone, marcar, rotulo
from organizador.ui.componentes.dialogos_grupo import resumo_compartilhado
from organizador.ui.componentes.icones import com_icone
from organizador.ui.tema import disciplinas_visual as V
from organizador.ui.tema.paleta import P

PAPEL = {"dono": ("Dono", P["acao"]), "moderador": ("Moderador", P["roxo"]), "membro": ("Membro", P["tx2"])}
ABAS = ("membros", "convites", "historico", "denuncias")
SITUACAO = {"ativo": ("Ativo", P["ok"]), "vencido": ("Vencido", P["tx3"]), "esgotado": ("Esgotado", P["tx3"]),
            "revogado": ("Revogado", P["perigo"])}


def _data(dt, com_hora=True):
    if dt is None:
        return ""
    local = dt.astimezone() if dt.tzinfo else dt
    return local.strftime("%d/%m/%Y %H:%M" if com_hora else "%d/%m/%Y")


def _icone_sala(chave):
    return V.icone(chave) if chave in V.ICONES else V.icone("livro")


def _limpar(layout):
    while layout.count():
        it = layout.takeAt(0)
        w = it.widget()
        if w is not None:
            w.deleteLater()
        elif it.layout() is not None:
            _limpar(it.layout())


def _botao(txt, principal=False, variante=None):
    b = QPushButton(txt)
    b.setMinimumHeight(36)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if principal:
        b.setObjectName("principal")
    if variante:
        marcar(b, variante=variante)
    return b


class Avatar(QWidget):
    """Círculo na cor do perfil com a inicial do nome (sem foto: nada de imagens no servidor)."""

    def __init__(self, nome, cor, lado=34, parent=None):
        super().__init__(parent)
        self._ini, self._cor = (nome.strip()[:1] or "?").upper(), cor
        self.setFixedSize(lado, lado)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QColor(self._cor)
        fundo = QColor(c)
        fundo.setAlpha(60)
        p.setPen(QPen(c, 1.5))
        p.setBrush(fundo)
        p.drawEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))
        p.setPen(QColor(P["tx"]))
        f = p.font()
        f.setBold(True)
        f.setPixelSize(max(11, self.width() // 2 - 2))
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._ini)


class CartaoSala(CartaoCor):
    abrir = Signal(object)

    def __init__(self, sala, parent=None):
        super().__init__(fundo=P["painel"], barra=sala.cor, larg_barra=4, realce=sala.cor, focavel=True, parent=parent)
        self.sala = sala
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"Sala {sala.nome}, {sala.membros} membros")
        self.setMinimumHeight(118)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 16, 14)
        v.setSpacing(8)
        topo = QHBoxLayout()
        topo.setSpacing(12)
        topo.addWidget(QuadroIcone(_icone_sala(sala.icone), sala.cor, 40), 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(rotulo(sala.nome, "secao", elidir=True))
        col.addWidget(rotulo(sala.descricao or "Sem descrição", "apoio", "mut", elidir=True))
        topo.addLayout(col, 1)
        v.addLayout(topo)
        rodape = QHBoxLayout()
        rodape.setSpacing(8)
        rodape.addWidget(rotulo("1 membro" if sala.membros == 1 else f"{sala.membros} membros", "apoio", "mut"))
        rodape.addStretch()
        if sala.arquivada:
            rodape.addWidget(Pilula("Arquivada", P["tx3"]))
        nome, cor = PAPEL[sala.papel]
        rodape.addWidget(Pilula(nome, cor))
        v.addLayout(rodape)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.abrir.emit(self.sala)


class VistaSalas(QWidget):
    abrir = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        self.titulo = rotulo("Minhas salas", "secao")
        v.addWidget(self.titulo)
        self.vazio = rotulo("Você ainda não está em nenhuma sala. Crie uma sala privada e convide seus colegas, ou "
                            "entre com o código de convite que alguém te mandou.", "corpo", "mut", quebra=True)
        v.addWidget(self.vazio)
        self.grade = QGridLayout()
        self.grade.setSpacing(14)
        v.addLayout(self.grade)
        self.t_arq = rotulo("Arquivadas", "secao")
        v.addWidget(self.t_arq)
        self.grade_arq = QGridLayout()
        self.grade_arq.setSpacing(14)
        v.addLayout(self.grade_arq)
        v.addStretch()

    def mostrar(self, salas):
        ativas = [s for s in salas if not s.arquivada]
        arquivadas = [s for s in salas if s.arquivada]
        self.titulo.setText(f"Minhas salas  ·  {len(ativas)}" if ativas else "Minhas salas")
        self.vazio.setVisible(not salas)
        for grade, lista in ((self.grade, ativas), (self.grade_arq, arquivadas)):
            _limpar(grade)
            for i, s in enumerate(lista):
                c = CartaoSala(s)
                c.abrir.connect(self.abrir)
                grade.addWidget(c, i // 2, i % 2)
            for col in (0, 1):
                grade.setColumnStretch(col, 1)
        self.t_arq.setVisible(bool(arquivadas))


class VistaSala(QWidget):
    """Uma sala. Sinais: voltar, acao(nome) para ações da sala, acao_membro(nome, membro), revogar(convite)."""
    voltar = Signal()
    acao = Signal(str)
    acao_membro = Signal(str, object)
    revogar = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sala = None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        self.b_voltar = _botao("Voltar às salas", variante="secundario")
        com_icone(self.b_voltar, "voltar", P["tx"], 16)
        self.b_voltar.clicked.connect(self.voltar)
        linha = QHBoxLayout()
        linha.addWidget(self.b_voltar)
        linha.addStretch()
        v.addLayout(linha)

        cab = QFrame()
        cab.setProperty("sup", "painel")
        hc = QHBoxLayout(cab)
        hc.setContentsMargins(18, 16, 18, 16)
        hc.setSpacing(14)
        self.icone = QuadroIcone(None, P["acao"], 46)
        hc.addWidget(self.icone, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(4)
        nome_l = QHBoxLayout()
        nome_l.setSpacing(10)
        self.nome = rotulo("", "titulo", elidir=True)
        self.p_papel = Pilula("Membro", P["tx2"])
        self.p_arq = Pilula("Arquivada", P["tx3"])
        nome_l.addWidget(self.nome, 1)
        nome_l.addWidget(self.p_papel, 0, Qt.AlignmentFlag.AlignVCenter)
        nome_l.addWidget(self.p_arq, 0, Qt.AlignmentFlag.AlignVCenter)
        col.addLayout(nome_l)
        self.desc = rotulo("", "compacto", "mut", quebra=True)
        col.addWidget(self.desc)
        self.compartilha = rotulo("", "apoio", quebra=True)
        col.addWidget(self.compartilha)
        acoes = QHBoxLayout()
        acoes.setSpacing(8)
        self.b_convidar = _botao("Convidar", principal=True)
        self.b_convidar.clicked.connect(lambda: self.acao.emit("convidar"))
        self.b_priv = _botao("O que compartilho")
        self.b_priv.clicked.connect(lambda: self.acao.emit("privacidade"))
        self.b_mais = QToolButton()
        self.b_mais.setText("Mais ações")
        self.b_mais.setMinimumHeight(36)
        self.b_mais.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.b_mais.setCursor(Qt.CursorShape.PointingHandCursor)
        self.menu = QMenu(self.b_mais)
        self.b_mais.setMenu(self.menu)
        for b in (self.b_convidar, self.b_priv, self.b_mais):
            acoes.addWidget(b)
        acoes.addStretch()
        col.addLayout(acoes)
        hc.addLayout(col, 1)
        v.addWidget(cab)

        seg = QFrame()
        seg.setObjectName("segmentado")
        hs = QHBoxLayout(seg)
        hs.setContentsMargins(3, 3, 3, 3)
        hs.setSpacing(2)
        self.abas = QButtonGroup(self)
        self.b_abas = {}
        for k, txt in (("membros", "Membros"), ("convites", "Convites"), ("historico", "Histórico"),
                       ("denuncias", "Denúncias")):
            b = QPushButton(txt)
            b.setCheckable(True)
            b.setMinimumHeight(32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            marcar(b, variante="segmento")
            self.abas.addButton(b)
            self.b_abas[k] = b
            hs.addWidget(b)
            b.clicked.connect(lambda _=False, k=k: self._aba(k))
        linha_abas = QHBoxLayout()
        linha_abas.addWidget(seg)
        linha_abas.addStretch()
        v.addLayout(linha_abas)

        self.pilha = QStackedWidget()
        self.paineis = {}
        for k in ABAS:
            f = QFrame()
            f.setProperty("sup", "painel")
            lay = QVBoxLayout(f)
            lay.setContentsMargins(18, 14, 18, 14)
            lay.setSpacing(6)
            self.paineis[k] = lay
            self.pilha.addWidget(f)
        v.addWidget(self.pilha)
        v.addStretch()
        self.b_abas["membros"].setChecked(True)

    def _aba(self, k):
        self.b_abas[k].setChecked(True)
        self.pilha.setCurrentIndex(ABAS.index(k))

    # ---------- preenchimento ----------
    def mostrar(self, d, manter_aba=True):
        sala = self.sala = d["sala"]
        self.icone.definir(chave=_icone_sala(sala.icone), cor=sala.cor)
        self.nome.setText(sala.nome)
        self.nome.setAccessibleName(f"Sala {sala.nome}")
        nome_papel, cor_papel = PAPEL[sala.papel]
        self.p_papel.definir(nome_papel, cor_papel)
        self.p_arq.setVisible(sala.arquivada)
        self.desc.setText(sala.descricao or "Sem descrição.")
        self.compartilha.setText(resumo_compartilhado(d["permissoes"]))
        marcar(self.compartilha, tom="mut" if not any(d["permissoes"].como_dict().values()) else "ok")
        self.b_convidar.setVisible(sala.administra and not sala.arquivada)
        self._menu_sala(sala, len(d["membros"]))
        self.b_abas["convites"].setVisible(sala.administra)
        self.b_abas["denuncias"].setVisible(sala.papel == "dono")
        self._membros(sala, d["membros"])
        self._convites(sala, d["convites"])
        self._historico(d["historico"])
        self._denuncias(d.get("denuncias", []), d["membros"])
        for lay in self.paineis.values():  # conteúdo no topo; a pilha tem a altura da aba mais alta
            lay.addStretch()
        escondida = any(self.b_abas[k].isChecked() and not self.b_abas[k].isVisibleTo(self) for k in ABAS)
        if not manter_aba or escondida:
            self._aba("membros")

    def _menu_sala(self, sala, n_membros):
        self.menu.clear()
        if sala.papel == "dono":
            self.menu.addAction("Editar nome e aparência", lambda: self.acao.emit("editar"))
            if sala.arquivada:
                self.menu.addAction("Reativar sala", lambda: self.acao.emit("reativar"))
            else:
                self.menu.addAction("Arquivar sala", lambda: self.acao.emit("arquivar"))
            self.menu.addSeparator()
            self.menu.addAction("Excluir sala…", lambda: self.acao.emit("excluir"))
            if n_membros == 1:  # sozinho, sair equivale a excluir
                return
        self.menu.addAction("Sair da sala…", lambda: self.acao.emit("sair"))

    def _linha(self, lay):
        h = QHBoxLayout()
        h.setSpacing(12)
        lay.addLayout(h)
        return h

    def _membros(self, sala, membros):
        lay = self.paineis["membros"]
        _limpar(lay)
        lay.addWidget(rotulo(f"{len(membros)} {'membro' if len(membros) == 1 else 'membros'}", "secao"))
        for m in membros:
            h = self._linha(lay)
            h.addWidget(Avatar(m.nome, m.cor))
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(rotulo(m.nome + ("  (você)" if m.sou_eu else ""), "corpo", elidir=True))
            if m.entrou_em:
                col.addWidget(rotulo(f"Entrou em {_data(m.entrou_em, False)}", "apoio", "mut"))
            h.addLayout(col, 1)
            nome_papel, cor = PAPEL[m.papel]
            h.addWidget(Pilula(nome_papel, cor), 0, Qt.AlignmentFlag.AlignVCenter)
            opcoes = self._opcoes_membro(sala, m)
            b = QPushButton()
            com_icone(b, "mais", P["tx"], 18)
            marcar(b, variante="fantasma")
            b.setToolTip(f"Ações para {m.nome}")
            b.setAccessibleName(f"Ações para {m.nome}")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedSize(36, 32)
            menu = QMenu(b)
            for txt, acao in opcoes:
                menu.addAction(txt, lambda a=acao, m=m: self.acao_membro.emit(a, m))
            b.clicked.connect(lambda _=False, b=b, menu=menu: menu.exec(b.mapToGlobal(b.rect().bottomLeft())))
            b.setVisible(bool(opcoes))
            sp = b.sizePolicy()
            sp.setRetainSizeWhenHidden(True)  # alinha as pílulas mesmo nas linhas sem menu
            b.setSizePolicy(sp)
            h.addWidget(b)

    @staticmethod
    def _opcoes_membro(sala, m):
        if m.sou_eu:
            return []
        out = []
        if sala.papel == "dono":
            if m.papel == "membro":
                out.append(("Tornar moderador", "moderador"))
            elif m.papel == "moderador":
                out.append(("Tornar membro comum", "membro"))
            out.append(("Transferir a sala para esta pessoa…", "transferir"))
        if (sala.papel == "dono" and m.papel != "dono") or (sala.papel == "moderador" and m.papel == "membro"):
            out.append(("Remover da sala…", "remover"))
        out.append(("Denunciar…", "denunciar"))
        return out

    def _convites(self, sala, convites):
        lay = self.paineis["convites"]
        _limpar(lay)
        topo = self._linha(lay)
        topo.addWidget(rotulo("Convites", "secao"), 1)
        if sala.administra and not sala.arquivada:
            novo = _botao("Novo convite")
            novo.clicked.connect(lambda: self.acao.emit("convidar"))
            topo.addWidget(novo)
        if not convites:
            lay.addWidget(rotulo("Nenhum convite criado ainda.", "compacto", "mut"))
            return
        lay.addWidget(rotulo("Por segurança, o código só aparece na hora em que é criado.", "apoio", "mut"))
        agora = datetime.now(timezone.utc)
        for c in convites:
            sit = c.situacao(agora)
            h = self._linha(lay)
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(rotulo(f"Criado em {_data(c.criado_em)}", "corpo"))
            col.addWidget(rotulo(f"Vale até {_data(c.expira_em)}  ·  {c.usos} de {c.usos_max} usos", "apoio", "mut"))
            h.addLayout(col, 1)
            nome, cor = SITUACAO[sit]
            h.addWidget(Pilula(nome, cor), 0, Qt.AlignmentFlag.AlignVCenter)
            if sit == "ativo":
                b = _botao("Revogar")
                b.setAccessibleName(f"Revogar convite criado em {_data(c.criado_em)}")
                b.clicked.connect(lambda _=False, c=c: self.revogar.emit(c))
                h.addWidget(b)

    def _historico(self, historico):
        lay = self.paineis["historico"]
        _limpar(lay)
        lay.addWidget(rotulo("Histórico da sala", "secao"))
        if not historico:
            lay.addWidget(rotulo("Nada registrado ainda.", "compacto", "mut"))
        for a in historico:
            h = self._linha(lay)
            h.addWidget(rotulo(descrever(a), "compacto", elidir=True), 1)
            h.addWidget(rotulo(_data(a.criado_em), "apoio", "mut"))

    def _denuncias(self, denuncias, membros):
        lay = self.paineis["denuncias"]
        _limpar(lay)
        lay.addWidget(rotulo("Denúncias", "secao"))
        lay.addWidget(rotulo("Só você, como dono, vê esta lista. Se precisar, remova a pessoa da sala pela aba "
                             "Membros.", "apoio", "mut", quebra=True))
        if not denuncias:
            lay.addWidget(rotulo("Nenhuma denúncia.", "compacto", "mut"))
        nomes = {m.usuario_id: m.nome for m in membros}
        for d in denuncias:
            contra = nomes.get(d.denunciado_id, "um ex-membro")
            de = nomes.get(d.denunciante_id, "um ex-membro")
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(rotulo(f"Sobre {contra}, enviada por {de}" + (f" em {_data(d.criado_em)}" if d.criado_em
                                                                         else ""), "apoio", "mut"))
            col.addWidget(rotulo(d.motivo, "corpo", quebra=True))
            lay.addLayout(col)
