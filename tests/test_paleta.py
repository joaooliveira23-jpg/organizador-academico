import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from organizador.ui.tema import calendario_visual, foco_visual, semana_visual, tarefas_visual
from organizador.ui.tema.paleta import COR_PRIO, COR_STATUS, P


def contraste(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


class TestPaletaUnica(unittest.TestCase):
    def test_telas_usam_a_mesma_paleta(self):
        from organizador.ui.tema.tema import C
        for tx, tx2, borda in ((C["tx"], C["mut"], C["bd"]), (semana_visual.S["tx"], semana_visual.S["tx2"], semana_visual.S["borda"]),
                               (foco_visual.F["tx"], foco_visual.F["tx2"], foco_visual.F["borda"]),
                               (calendario_visual.CAL["texto"], calendario_visual.CAL["texto2"], calendario_visual.CAL["borda"])):
            self.assertEqual((tx, tx2, borda), (P["tx"], P["tx2"], P["borda"]))

    def test_prioridade_e_status_iguais_em_todas_as_telas(self):
        self.assertIs(semana_visual.COR_PRIO, COR_PRIO)
        self.assertIs(tarefas_visual.COR_STATUS, COR_STATUS)

    def test_contraste_do_texto(self):
        for fundo in (P["fundo"], P["painel"], P["cartao"], P["controle"]):
            self.assertGreaterEqual(contraste(P["tx"], fundo), 7, fundo)
            self.assertGreaterEqual(contraste(P["tx2"], fundo), 4.5, fundo)
        self.assertGreaterEqual(contraste(P["sobre_acao"], P["acao"]), 4.5)


if __name__ == "__main__":
    unittest.main()
