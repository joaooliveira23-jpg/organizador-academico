"""Folha de estilo ÚNICA do app, gerada a partir da paleta (paleta.py) e da escala (escala.py) e aplicada uma vez,
na aplicação, antes da primeira janela (app.py). As telas NÃO montam folhas de estilo: marcam os widgets com
objectName ou com propriedades (papel, tom, sup, variante, estado...) e as regras abaixo fazem o resto.
O que depende de dados (cor da disciplina/categoria) é desenhado pelos componentes de componentes/base.py."""
from organizador.ui.tema.calendario_visual import CAL as K
from organizador.ui.tema.escala import FONTE, PESO, RAIO
from organizador.ui.tema.foco_visual import F
from organizador.ui.tema.paleta import P


def _rgba(cor, a):
    return f"rgba({int(cor[1:3], 16)},{int(cor[3:5], 16)},{int(cor[5:7], 16)},{a})"


def _mix(base, cor, t):
    a = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(cor[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x * (1 - t) + y * t) for x, y in zip(a, b))


def _papeis():
    out = []
    for nome, px in FONTE.items():
        peso = f" font-weight: {PESO[nome]};" if nome in PESO else ""
        out.append(f'*[papel="{nome}"] {{ font-size: {px}px;{peso} }}')
    return "\n".join(out)


def _tons():
    tons = dict(normal=P["tx"], mut=P["tx2"], fraco=P["tx3"], acao=P["acao"], hoje=P["hoje"], ok=P["ok"], perigo=P["perigo"],
                alerta=P["alerta"], ambar=P["ambar"], roxo=P["roxo"])
    return "\n".join(f'*[tom="{k}"] {{ color: {v}; }}' for k, v in tons.items())


BASE = f"""
* {{ font-family: 'Segoe UI'; font-size: {FONTE['corpo']}px; color: {P['tx']}; }}
QLabel {{ background: transparent; }}
QMainWindow, QDialog, QWidget#pagina {{ background: {P['fundo']}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: 0; }}
QWidget#lateral {{ background: {P['lateral']}; border-right: 1px solid {P['borda']}; }}
QLabel#marca {{ font-size: {FONTE['secao'] + 1}px; font-weight: 700; }}
QListWidget#menu {{ background: transparent; border: 0; outline: 0; font-size: {FONTE['compacto']}px; }}
QListWidget#menu::item {{ padding: 9px 12px; border-radius: {RAIO['s']}px; margin: 1px 4px; }}
QListWidget#menu::item:hover {{ background: {P['painel']}; }}
QListWidget#menu::item:selected {{ background: {_rgba(P['acao'], 42)}; color: #FFFFFF; }}
QListWidget#menu:focus {{ outline: 0; }}

/* campos */
QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QDateEdit, QTimeEdit, QSpinBox {{ background: {P['painel']}; border: 1px solid {P['borda']};
  border-radius: {RAIO['s']}px; padding: 6px 8px; }}
QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus, QDateEdit:focus, QTimeEdit:focus, QSpinBox:focus {{ border-color: {P['acao']}; }}
QComboBox QAbstractItemView {{ background: {P['painel']}; selection-background-color: {P['controle']}; }}

/* botões: padrão, principal, link, fantasma (só ícone), secundário, filtro/chip */
QPushButton, QToolButton {{ background: {P['controle']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px; padding: 7px 14px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {P['acao']}; }}
QPushButton:focus, QToolButton:focus {{ border-color: {P['acao']}; background: {_rgba(P['acao'], 30)}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {P['tx3']}; }}
QPushButton#principal, *[variante="principal"] {{ background: {P['acao']}; border: 1px solid {P['acao']}; color: {P['sobre_acao']}; font-weight: 600; }}
QPushButton#principal:hover, *[variante="principal"]:hover {{ background: {P['acao_hover']}; border-color: {P['acao_hover']}; }}
QPushButton#principal:focus, *[variante="principal"]:focus {{ border-color: #FFFFFF; }}
QPushButton#principal:disabled, *[variante="principal"]:disabled {{ background: {P['controle']}; color: {P['tx3']}; border-color: {P['borda']}; }}
QPushButton#link {{ background: transparent; border: 0; text-align: left; padding: 4px 2px; }}
QPushButton#link:hover {{ color: {P['acao']}; }}
QPushButton#link:focus {{ border: 0; text-decoration: underline; color: {P['acao']}; }}
QPushButton#link[feita="true"] {{ text-decoration: line-through; color: {P['tx2']}; }}
*[variante="linkSutil"] {{ background: transparent; border: 0; padding: 0 6px; color: {P['tx2']}; font-size: {FONTE['apoio']}px;
  text-decoration: underline; }}
*[variante="linkSutil"][colado="true"] {{ padding: 0; }}
*[variante="linkSutil"]:hover, *[variante="linkSutil"]:focus {{ color: {P['hoje']}; border: 0; }}
*[variante="fantasma"] {{ border: 0; background: transparent; color: {P['tx2']}; padding: 2px 6px; border-radius: 6px; }}
*[variante="fantasma"]:hover {{ color: {P['tx']}; background: {_rgba(P['tx'], 18)}; }}
*[variante="fantasma"]:focus {{ border: 1px solid {P['acao']}; }}
*[compacto="true"] {{ padding: 0; }}
*[variante="secundario"] {{ background: {P['controle']}; color: {P['tx']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px;
  padding: 0 14px; font-size: {FONTE['compacto']}px; }}
*[variante="secundario"]:hover {{ border-color: {P['hoje']}; }}
*[variante="secundario"]:focus {{ border-color: {P['acao']}; background: {_rgba(P['acao'], 30)}; }}
*[variante="filtro"] {{ background: {P['controle']}; color: {P['tx']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px; padding: 0 12px; }}
*[variante="filtro"][ativo="true"] {{ background: {_rgba(P['hoje'], 40)}; border-color: {P['hoje']}; }}
*[variante="chip"] {{ background: {P['controle']}; color: {P['tx2']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px;
  padding: 0 12px; font-size: {FONTE['apoio']}px; font-weight: 500; }}
*[variante="chip"]:hover {{ border-color: {P['hoje']}; }}
*[variante="chip"]:checked {{ background: {_rgba(P['hoje'], 40)}; color: {P['hoje']}; border-color: {P['hoje']}; font-weight: 700; }}
*[variante="rapido"] {{ background: {P['controle']}; color: {P['tx']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px; padding: 0 14px; }}
*[variante="rapido"]:checked {{ background: {P['acao']}; color: {P['sobre_acao']}; border-color: {P['acao']}; font-weight: 700; }}
*[variante="rapido"][rapido="todas"]:hover {{ border-color: {P['tx2']}; }}
*[variante="rapido"][rapido="pendentes"]:hover {{ border-color: {P['acao']}; }}
*[variante="rapido"][rapido="concluidas"]:hover {{ border-color: {P['ok']}; }}
*[variante="rapido"][rapido="atrasadas"]:hover {{ border-color: {P['perigo']}; }}
QToolButton::menu-indicator {{ image: none; }}

/* menus, listas, tabelas */
QMenu {{ background: {P['painel']}; border: 1px solid {P['borda']}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {P['controle']}; }}
QTableWidget, QListWidget {{ background: {P['painel']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px; gridline-color: {P['borda']}; }}
QTableWidget::item {{ padding: 4px; }}
QTableWidget::item:selected, QListWidget::item:selected {{ background: {_rgba(P['acao'], 50)}; }}
QHeaderView::section {{ background: {P['painel']}; border: 0; border-bottom: 1px solid {P['borda']}; padding: 8px; color: {P['tx2']}; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {P['tx2']}; background: transparent; }}
QCheckBox::indicator:checked {{ background: {P['ok']}; border-color: {P['ok']}; }}
QCheckBox:focus {{ color: {P['acao']}; }}

/* rolagem e progresso */
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {P['controle']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {P['controle']}; border-radius: 5px; min-width: 30px; }}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{ background: {P['borda']}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QProgressBar {{ background: {P['controle']}; border: 0; border-radius: 5px; max-height: 10px; }}
QProgressBar::chunk {{ background: {P['ok']}; border-radius: 5px; }}

/* superfícies */
QFrame#painel, QFrame[sup="painel"] {{ background: {P['painel']}; border: 1px solid {P['borda']}; border-radius: {RAIO['l']}px; }}
QFrame[sup="painelG"] {{ background: {P['painel']}; border: 1px solid {P['borda']}; border-radius: {RAIO['xl']}px; }}
QFrame[sup="cartao"] {{ background: {P['cartao']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px; }}
QFrame#linha {{ background: transparent; border: 0; border-bottom: 1px solid {P['borda']}; }}
QFrame#sepV {{ background: {P['borda']}; border: 0; }}
QFrame#sepH {{ background: {P['borda']}; border: 0; }}
QProgressBar#metaBarra {{ background: {P['borda']}; border: 0; border-radius: 4px; }}
QProgressBar#metaBarra::chunk {{ background: {P['acao']}; border-radius: 4px; }}
QFrame#segmentado {{ background: {P['controle']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px; }}
*[variante="segmento"] {{ background: transparent; color: {P['tx']}; border: 0; border-radius: 7px; padding: 0 14px;
  font-size: {FONTE['compacto']}px; }}
*[variante="segmento"]:hover {{ background: {P['hover']}; }}
*[variante="segmento"]:checked {{ background: {P['acao']}; color: {P['sobre_acao']}; font-weight: 700; }}
*[variante="segmento"]:focus {{ border: 1px solid {P['acao_hover']}; }}
QWidget[sup="transparente"] {{ background: transparent; }}
QDialog#popover {{ background: {P['painel']}; border: 1px solid {P['borda']}; border-radius: {RAIO['l']}px; }}

/* textos por papel (tamanho/peso), tom (cor) e detalhes */
QLabel#titulo {{ font-size: {FONTE['titulo']}px; font-weight: 700; }}
QLabel#subtitulo {{ font-size: {FONTE['secao']}px; font-weight: 600; }}
QLabel#mut {{ color: {P['tx2']}; }}
{_papeis()}
{_tons()}
*[peso="forte"] {{ font-weight: 700; }}
*[peso="medio"] {{ font-weight: 600; }}
*[peso="normal"] {{ font-weight: 400; }}
*[riscado="true"] {{ text-decoration: line-through; }}
*[italico="true"] {{ font-style: italic; }}
"""

SEMANA = f"""
QLabel#periodo {{ background: {P['controle']}; border: 1px solid {P['borda']}; border-radius: {RAIO['m']}px; padding: 0 14px;
  font-size: {FONTE['corpo']}px; }}
QFrame#dia {{ background: {P['painel']}; border: 1px solid {P['borda']}; border-radius: {RAIO['l']}px; }}
QFrame#dia[tem="true"] {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:0.22,stop:0 {_rgba(P['ok'], 24)},stop:1 {P['painel']}); }}
QFrame#dia[hoje="true"] {{ border-color: {P['hoje']}; background: {_mix(P['painel'], P['hoje'], 0.06)}; }}
QFrame#dia[hoje="true"][tem="true"] {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:0.22,stop:0 {_rgba(P['ok'], 24)},
  stop:1 {_mix(P['painel'], P['hoje'], 0.06)}); }}
QFrame#painelSem {{ background: {P['painel']}; border: 1px solid {P['borda']}; border-radius: 13px; }}
QFrame#painelSem[tipo="atencao"] {{ background: {_mix(P['painel'], P['perigo'], 0.05)}; border-color: {_rgba(P['perigo'], 70)}; }}
QFrame#painelSem[tipo="prazos"] {{ border-color: {_rgba(P['roxo'], 60)}; }}
QFrame#painelSem[tipo="anteriores"] {{ background: {_mix(P['painel'], P['ambar'], 0.05)}; border-color: {_rgba(P['ambar'], 70)}; }}
QFrame#blocoData {{ background: {_rgba(P['roxo'], 30)}; border: 1px solid {_rgba(P['roxo'], 90)}; border-radius: {RAIO['m']}px; }}
"""

CALENDARIO = f"""
QWidget#cal_pag, QWidget#cal_cont {{ background: {K['fundo']}; }}
QLabel#cal_mes {{ font-size: {FONTE['destaque']}px; font-weight: 600; color: {K['texto']}; }}
QLabel#cal_semana {{ font-size: {FONTE['compacto']}px; font-weight: 600; color: {K['texto2']}; }}
QPushButton#cal_btn {{ background: {K['controle']}; border: 1px solid {K['borda']}; border-radius: {RAIO['m']}px; padding: 0 12px;
  min-height: 36px; color: {K['texto']}; }}
QPushButton#cal_btn:hover {{ background: {K['hover']}; border-color: #35506B; }}
QPushButton#cal_btn:focus {{ border-color: {P['acao']}; background: {_rgba(P['acao'], 30)}; }}
QPushButton#cal_btn:checked {{ background: {K['hover']}; border-color: {K['destaque']}; }}
QPushButton#cal_btn[atual="true"] {{ background: {K['destaque']}; border-color: {K['destaque']}; color: {P['sobre_acao']}; font-weight: 600; }}
QPushButton#cal_primario {{ background: {K['destaque']}; border: 1px solid {K['destaque']}; border-radius: {RAIO['m']}px; padding: 0 16px;
  min-height: 36px; color: {P['sobre_acao']}; font-weight: 600; }}
QPushButton#cal_primario:hover {{ background: {P['acao_hover']}; border-color: {P['acao_hover']}; }}
QPushButton#cal_primario:focus {{ border-color: #FFFFFF; }}
QPushButton#cal_link {{ background: transparent; border: 0; padding: 2px 4px; color: {K['destaque']}; font-size: {FONTE['apoio']}px; }}
QPushButton#cal_link:hover, QPushButton#cal_link:focus {{ color: {P['acao_hover']}; border: 0; }}
QComboBox#cal_combo {{ background: {K['controle']}; border: 1px solid {K['borda']}; border-radius: {RAIO['m']}px; padding: 4px 10px; min-height: 22px; }}
QComboBox#cal_combo:hover {{ border-color: #35506B; }}
QLineEdit#cal_busca {{ background: {K['controle']}; border: 1px solid {K['borda']}; border-radius: {RAIO['m']}px; padding: 0 10px; min-height: 34px; }}
QLineEdit#cal_busca:focus {{ border-color: {K['destaque']}; }}
QFrame#cal_leg {{ background: {K['celula']}; border: 1px solid {K['borda']}; border-radius: {RAIO['m']}px; }}
QDialog#popover_cal, QDialog#popover_dia {{ background: {K['controle']}; border: 1px solid {K['popover_borda']}; border-radius: {RAIO['l']}px; }}
"""

FOCO = f"""
QWidget#focoPagina {{ background: {F['fundo']}; }}
QLabel#focoSub, QLabel#focoMut {{ color: {F['tx2']}; }}
QFrame#focoCartao {{ background: {F['cartao']}; border: 1px solid {F['borda']}; border-radius: 14px; }}
QPushButton#modo {{ background: transparent; border: 0; border-radius: {RAIO['m']}px; padding: 8px 22px; color: {F['tx2']}; font-weight: 600; }}
QPushButton#modo:checked {{ background: {F['ciano']}; color: {P['sobre_acao']}; }}
QPushButton#modo:focus {{ color: {F['tx']}; }}
QPushButton#modo:disabled:!checked {{ color: {F['borda']}; }}
QFrame#modoCaixa {{ background: {F['sec']}; border: 1px solid {F['borda']}; border-radius: {RAIO['l']}px; }}
QPushButton#iniciar {{ background: {F['ciano']}; color: {P['sobre_acao']}; border: 0; border-radius: 26px; padding: 0 34px; min-height: 52px;
  font-size: {FONTE['secao']}px; font-weight: 700; }}
QPushButton#iniciar:hover {{ background: {P['acao_hover']}; }}
QPushButton#iniciar:focus {{ background: {P['acao_hover']}; }}
QPushButton#iniciar:disabled {{ background: {F['sec']}; color: {F['tx2']}; }}
QPushButton#iniciarPausa {{ background: {F['ambar']}; color: #1A1203; border: 0; border-radius: 26px; padding: 0 34px;
  min-height: 52px; font-size: {FONTE['secao']}px; font-weight: 700; }}
QPushButton#iniciarPausa:focus {{ background: #FCD34D; }}
QPushButton#redondo {{ background: {F['sec']}; border: 1px solid {F['borda']}; border-radius: 22px; min-width: 44px; max-width: 44px;
  min-height: 44px; max-height: 44px; color: {F['tx']}; padding: 0; }}
QPushButton#redondo:hover {{ border-color: {F['ciano']}; }}
QPushButton#redondo:focus {{ border-color: {P['acao']}; background: {_rgba(P['acao'], 30)}; }}
QPushButton#secundario {{ background: {F['sec']}; border: 1px solid {F['borda']}; border-radius: 22px; padding: 0 22px; min-height: 44px;
  color: {F['tx']}; font-weight: 600; }}
QPushButton#secundario:hover {{ border-color: {F['ciano']}; }}
QPushButton#secundario:focus {{ border-color: {P['acao']}; background: {_rgba(P['acao'], 30)}; }}
QPushButton#aba {{ background: transparent; border: 0; border-bottom: 2px solid transparent; padding: 8px 14px; color: {F['tx2']}; font-weight: 600; }}
QPushButton#aba:checked {{ color: {F['ciano']}; border-bottom: 2px solid {F['ciano']}; }}
QPushButton#aba:focus {{ color: {F['tx']}; }}
QLineEdit#focoBusca {{ background: {F['sec']}; border: 1px solid {F['borda']}; border-radius: {RAIO['m']}px; padding: 8px 12px; color: {F['tx']}; }}
QLineEdit#focoBusca:focus {{ border-color: {P['acao']}; }}
QCheckBox#focoChk {{ color: {F['tx2']}; }}
QPushButton#cartaoManual {{ background: {F['cartao']}; border: 1px solid {F['borda']}; border-radius: 14px; padding: 14px 16px;
  text-align: left; color: {F['tx']}; font-weight: 600; }}
QPushButton#cartaoManual:hover {{ border-color: {F['ciano']}; }}
QPushButton#cartaoManual:focus {{ border-color: {P['acao']}; background: {_rgba(P['acao'], 30)}; }}
QPushButton#sair {{ background: transparent; border: 1px solid {F['borda']}; border-radius: 16px; padding: 6px 14px; color: {F['tx2']}; }}
QPushButton#sair:hover, QPushButton#sair:focus {{ color: {F['tx']}; border-color: {F['tx2']}; }}
QWidget#focoImersivo {{ background: {F['fundo_imersivo']}; }}
"""

OUTRAS = f"""
QLabel#caminho {{ background: {P['controle']}; border: 1px solid {P['borda']}; border-radius: {RAIO['s']}px; padding: 7px 10px;
  font-family: Consolas, 'Cascadia Mono', monospace; font-size: {FONTE['apoio']}px; }}
"""

FOLHA = BASE + SEMANA + CALENDARIO + FOCO + OUTRAS
