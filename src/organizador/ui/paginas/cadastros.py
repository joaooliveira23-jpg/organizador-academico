"""Aba Disciplinas e Categorias: lista de disciplinas (esquerda) + detalhe da selecionada (direita).
Toda regra (progresso, vínculos, arquivar, remover) vem do CadastroServico; as regras visuais (camadas, colunas, busca)
vêm de `disciplinas_visual`. Aqui só se desenha e se conversa com o usuário."""
from PySide6.QtCore import Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QColorDialog, QGridLayout, QMessageBox, QVBoxLayout, QWidget)
from organizador.servicos.cadastro_servico import CadastroErro, DependenciaErro
from organizador.ui.componentes.dialogo_categoria import DialogoGerenciarCategorias, salvar_categoria
from organizador.ui.componentes.dialogo_disciplina import DialogoDisciplina
from organizador.ui.componentes.dialogo_tarefa import DialogoTarefa
from organizador.ui.componentes.base import marcar
from organizador.ui.componentes.icones import com_icone
from organizador.ui.tema import disciplinas_visual as V
from organizador.ui.tema.semana_visual import S
from organizador.utilitarios.datas import hoje
from organizador.ui.paginas.cadastros_componentes import _quadro, _texto, _limpar, CartaoDisciplina, CartaoCategoria
from organizador.ui.paginas.cadastros_montagem import MontagemCadastros


class PaginaCadastros(MontagemCadastros, QWidget):
    def __init__(self, ctx, abrir_tarefas=None):
        """`abrir_tarefas(disciplina_id, categoria_id)` leva à aba Tarefas já filtrada (fornecido pela janela principal)."""
        super().__init__()
        self.setObjectName("pagina")
        self.ctx, self.abrir_tarefas = ctx, abrir_tarefas
        self.sel_id, self.estado, self.lista_aberta = None, "ativas", True
        self.cartoes, self.cards_cat, self.acoes_menu, self._res = {}, [], [], None
        self._todas, self.vis, self._wd = [], [], 700
        self._camada, self._lado, self._info_cols, self._cat_cols, self._acoes_linha, self._pronto = None, None, 0, 0, None, False
        self._ident_linha = self._cat_cab_linha = None
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(24, 20, 24, 16)
        self.v.setSpacing(14)
        self.v.addWidget(self._cabecalho())
        self.corpo = QWidget()
        self.gc = QGridLayout(self.corpo)
        self.gc.setContentsMargins(0, 0, 0, 0)
        self.gc.setHorizontalSpacing(14)
        self.gc.setVerticalSpacing(12)
        self.painel_lista = self._painel_lista()
        self.painel_det = self._painel_detalhe()
        self.v.addWidget(self.corpo, 1)
        self._layout_corpo(True)

    def _alternar_lista(self):
        self.lista_aberta = not self.lista_aberta
        self._adaptar()

    def _aplicar_lista_aberta(self):
        aberta = self.lista_aberta or self._lado
        for w in (self.busca, self.filtros_w, self.rol_lista):
            w.setVisible(aberta)
        com_icone(self.b_recolher, "expandir" if aberta else "avancar", S["tx2"])
        d = self._por_id(self.sel_id)
        self.lbl_sel_compacta.setVisible(not aberta and d is not None)
        self.lbl_sel_compacta.setText(f"Selecionada: {d['nome']}" if d else "")

    # ================= dados e renderização =================
    def _por_id(self, i):
        return next((d for d in self._todas if d["id"] == i), None)

    def _mudou_filtro(self):
        if self._pronto:
            self.atualizar()

    def _set_estado(self, k):
        self.estado = k
        self.atualizar()

    def atualizar(self):
        self._todas = self.ctx.cadastros.listar_disciplinas("todas")
        self.vis = V.filtrar(self._todas, self.busca.text(), self.estado)
        self.sel_id = V.selecao_apos(self.vis, self.sel_id)
        for k, b in self.b_estado.items():
            b.setChecked(k == self.estado)
        self.lbl_titulo.setText(V.titulo_lista(len(self.vis)))
        self._render_lista()
        self._render_detalhe()
        self._pronto = True
        self._adaptar()

    def _render_lista(self):
        _limpar(self.lista)
        self.cartoes = {}
        if not self.vis:
            self.lista.addWidget(_texto(V.VAZIO["nenhuma"] + "." if not self._todas else V.VAZIO["sem_resultado"], 13, S["tx2"]))
        for d in self.vis:
            c = CartaoDisciplina(d)
            c.definir_sel(d["id"] == self.sel_id)
            c.clicado.connect(self._selecionar)
            self.cartoes[d["id"]] = c
            self.lista.addWidget(c)
        self.lista.addStretch()

    @Slot(int)

    def _selecionar(self, did):
        if did == self.sel_id:
            return
        self.sel_id = did
        for i, c in self.cartoes.items():
            c.definir_sel(i == did)
        self._render_detalhe()
        self._aplicar_lista_aberta()

    def _render_detalhe(self):
        d = self._por_id(self.sel_id)
        if d is None:
            sem_nenhuma = not self._todas
            self.ph_texto.setText(V.VAZIO["nenhuma"] if sem_nenhuma else V.VAZIO["selecione"])
            self.b_primeira.setVisible(sem_nenhuma)
            self.pilha_det.setCurrentIndex(0)
            return
        self.pilha_det.setCurrentIndex(1)
        cor = d["cor"]
        arq = bool(d["arquivada"])
        self.f_ident.definir(barra=cor)
        _limpar(self.ident_icone_l)
        self.ident_icone_l.addWidget(_quadro(V.icone(d.get("icone")), cor, 56))
        self.lbl_nome.setText(d["nome"])
        cod = (d.get("codigo") or "").strip()
        self.lbl_codigo.setText(f"Código {cod}" if cod else "")
        self.lbl_codigo.setVisible(bool(cod))  # código só aparece quando existe
        self.tag_arq.setVisible(arq)
        self.b_arq.setText("Reativar" if arq else "Arquivar")
        com_icone(self.b_arq, "restaurar" if arq else "arquivar", S["tx"])
        # info
        prof, sem = (d.get("professor") or "").strip(), (d.get("periodo_letivo") or "").strip()
        for k, txt in (("professor", prof), ("semestre", sem), ("cor", cor.upper())):
            f, val, q = self.info[k]
            val.setText(txt or "Não informado")
            marcar(val, peso="forte" if txt else "normal", tom="normal" if txt else "fraco")
        self.info["cor"][2].definir(cor=cor, modo="bolha")  # a bolinha da cor substitui o ícone
        # descrição
        desc = (d.get("descricao") or "").strip()
        self.lbl_desc.setText(desc or V.VAZIO["sem_descricao"])
        marcar(self.lbl_desc, tom="mut" if desc else "fraco", italico=not desc)
        # progresso (sempre das tarefas reais)
        r = self.ctx.cadastros.resumo_disciplina(d["id"], hoje())
        self._res = r
        tem = r["total"] > 0
        self.lbl_pct.setText(V.texto_percentual(r))
        self.lbl_pct.setVisible(tem)
        self.barra.setValue(V.valor_barra(r))
        self.barra.setVisible(tem)
        self.f_cont.setVisible(tem)
        self.f_sem_tarefas.setVisible(not tem)
        self.b_add_vazio.setEnabled(not arq)
        for k, (l, rot) in self.cont.items():
            l.setText(f"{rot}  {r[k]}")
        # ações
        for b in (self.b_add_tarefa, self.b_add_vazio):
            b.setEnabled(not arq)
            b.setToolTip("Reative a disciplina para adicionar tarefas." if arq else "")
        self._montar_menu(arq)
        self._render_categorias()

    def _montar_menu(self, arq):
        self.menu.clear()
        self.acoes_menu = [("Editar disciplina", self._editar), ("Alterar cor", self._alterar_cor),
                           ("Reativar disciplina" if arq else "Arquivar disciplina", self._alternar_arquivo),
                           ("Visualizar tarefas", self._ver_tarefas), (None, None), ("Remover disciplina…", self._remover)]
        for txt, fn in self.acoes_menu:
            if txt is None:
                self.menu.addSeparator()
            else:
                self.menu.addAction(txt, fn)

    def _render_categorias(self):
        _limpar(self.gcat)
        self.cards_cat = []
        d = self._por_id(self.sel_id)
        cats = self.ctx.cadastros.categorias_da_disciplina(d["id"]) if d else []
        cols = V.colunas_categorias(self._wd)
        self._cat_cols = cols
        for i, (c, (r, k)) in enumerate(zip(cats, V.grade(len(cats), cols))):
            card = CartaoCategoria(c)
            card.clicado.connect(self._abrir_categoria)
            self.cards_cat.append(card)
            self.gcat.addWidget(card, r, k)
        for k in range(3):
            self.gcat.setColumnStretch(k, 1 if k < cols else 0)
        self.f_cat_grade.setVisible(bool(cats))
        self.f_cat_vazio.setVisible(not cats)

    # ================= ações =================
    def _form_disciplina(self, d=None):
        """Abre o formulário; se o serviço recusar (ex.: nome repetido) reabre com o que foi digitado. Devolve o id ou None."""
        base = d
        while True:
            dlg = DialogoDisciplina(base, self)
            if not dlg.exec():
                return None
            dados = dlg.dados()
            try:
                if d:
                    self.ctx.cadastros.editar_disciplina(d["id"], **dados)
                    return d["id"]
                return self.ctx.cadastros.criar_disciplina(**dados)
            except CadastroErro as e:
                QMessageBox.warning(self, "Disciplina", str(e))
                base = dict(dados, id=(d or {}).get("id"))

    def _nova_disciplina(self):
        i = self._form_disciplina()
        if i:
            if self.estado == "arquivadas":
                self.estado = "ativas"
            self.busca.blockSignals(True)
            self.busca.clear()  # garante que a nova disciplina apareça
            self.busca.blockSignals(False)
            self.sel_id = i
            self.atualizar()

    def _editar(self):
        d = self._por_id(self.sel_id)
        if d and self._form_disciplina(d):
            self.atualizar()

    def _alterar_cor(self):
        d = self._por_id(self.sel_id)
        if not d:
            return
        c = QColorDialog.getColor(QColor(d["cor"]), self, "Cor da disciplina")
        if c.isValid():
            self.ctx.cadastros.editar_disciplina(d["id"], cor=c.name())
            self.atualizar()

    def _alternar_arquivo(self):
        d = self._por_id(self.sel_id)
        if not d:
            return
        if d["arquivada"]:
            self.ctx.cadastros.reativar(d["id"])
        else:
            pend = self.ctx.cadastros.dependencias_disciplina(d["id"])["pendentes"]
            if pend and QMessageBox.question(
                    self, "Arquivar disciplina",
                    f"“{d['nome']}” tem {pend} tarefa(s) pendente(s).\n\nElas NÃO serão concluídas nem apagadas e continuarão visíveis "
                    "em Tarefas, Minha Semana e Calendário. A disciplina só deixa de ser oferecida para novas tarefas.\n\nArquivar mesmo assim?"
            ) != QMessageBox.StandardButton.Yes:
                return
            self.ctx.cadastros.arquivar(d["id"])
        self.atualizar()

    def _remover(self):
        d = self._por_id(self.sel_id)
        if not d:
            return
        cad = self.ctx.cadastros
        dep = cad.dependencias_disciplina(d["id"])
        if not cad.tem_vinculos(dep):
            if QMessageBox.question(self, "Remover disciplina", f"Remover definitivamente “{d['nome']}”?") == QMessageBox.StandardButton.Yes:
                cad.remover_disciplina(d["id"])
                self.atualizar()
            return
        partes = [f"{n} {rot}" for n, rot in ((dep["tarefas"], "tarefa(s)"), (dep["lixeira"], "tarefa(s) na lixeira"),
                                               (dep["eventos"], "evento(s)"), (dep["sessoes"], "sessão(ões) de foco")) if n]
        mb = QMessageBox(self)
        mb.setIcon(QMessageBox.Icon.Warning)
        mb.setWindowTitle("Remover disciplina")
        mb.setText(f"“{d['nome']}” possui vínculos: {', '.join(partes)}.\n\nO recomendado é ARQUIVAR: nada se perde e você pode "
                   "reativar depois.\n\nSe remover mesmo assim, nenhuma tarefa, evento ou sessão é apagado — todos apenas ficam sem disciplina.")
        b_arq = mb.addButton("Arquivar (recomendado)", QMessageBox.ButtonRole.AcceptRole)
        b_rem = mb.addButton("Remover e desvincular", QMessageBox.ButtonRole.DestructiveRole)
        mb.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        mb.setDefaultButton(b_arq)
        mb.exec()
        escolhido = mb.clickedButton()
        if escolhido is b_arq:
            if not d["arquivada"]:
                cad.arquivar(d["id"])
        elif escolhido is b_rem:
            try:
                cad.remover_disciplina(d["id"], desvincular=True)
            except DependenciaErro:
                return
        else:
            return
        self.atualizar()

    def _nova_tarefa(self):
        d = self._por_id(self.sel_id)
        if not d or d["arquivada"]:
            return
        dlg = DialogoTarefa(self.ctx, {"disciplina_id": d["id"]})
        if dlg.exec():
            try:
                self.ctx.tarefas.criar(**dlg.dados())
            except ValueError as e:
                QMessageBox.warning(self, "Tarefa", str(e))
            self.atualizar()

    def _nova_categoria(self):
        if salvar_categoria(self.ctx, self):
            QMessageBox.information(self, "Categoria", "Categoria criada. Ela aparece em “Categorias relacionadas” quando uma tarefa "
                                                       "desta disciplina passar a usá-la (nenhuma tarefa foi criada).")
            self.atualizar()

    def _gerenciar(self):
        dlg = DialogoGerenciarCategorias(self.ctx, self)
        dlg.exec()
        self.atualizar()  # nomes/cores/remoções podem ter mudado
        if dlg.abrir_tarefas is not None and self.abrir_tarefas:
            self.abrir_tarefas(None, dlg.abrir_tarefas)

    def _ver_tarefas(self):
        if self.sel_id is not None and self.abrir_tarefas:
            self.abrir_tarefas(self.sel_id, None)

    @Slot(int)

    def _abrir_categoria(self, cid):
        if self.sel_id is not None and self.abrir_tarefas:
            self.abrir_tarefas(self.sel_id, cid)
