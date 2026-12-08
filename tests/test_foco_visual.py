import unittest

from organizador.ui.tema.foco_visual import F, estado_visual, hms, marcador, mmss, tempo_curto, texto_ciclo


def sessao(**k):
    base = {"estado": "running", "tipo": "foco", "modo": "pomodoro", "exibir_s": 900}
    return {**base, **k}


class TestFocoVisual(unittest.TestCase):
    def test_formatadores(self):
        self.assertEqual(hms(3725), "01:02:05")
        self.assertEqual(mmss(1500), "25:00")
        self.assertEqual(hms(-5), "00:00:00")
        self.assertEqual([tempo_curto(x) for x in (45, 1500, 3600, 8100, 0)], ["45 s", "25 min", "1 h", "2 h 15 min", "0 min"])

    def test_marcador_por_modo(self):
        self.assertEqual(marcador(sessao()), "15:00")  # pomodoro: regressivo mm:ss
        self.assertEqual(marcador(sessao(modo="livre", exibir_s=3725)), "01:02:05")  # livre: progressivo h:mm:ss

    def test_cores_por_estado(self):
        self.assertEqual(estado_visual(None, "pomodoro")[1:], (F["ciano_lum"], "parado"))
        self.assertEqual(estado_visual(None, "livre")[1], F["turquesa"])
        self.assertEqual(estado_visual(None, "pomodoro", recente=True), ("Sessão concluída", F["verde"], "concluida"))
        self.assertEqual(estado_visual(sessao(estado="paused"), "pomodoro"), ("Pausado", F["ambar"], "pausado"))
        self.assertEqual(estado_visual(sessao(tipo="pausa_longa"), "pomodoro"), ("Pausa longa", F["roxo"], "intervalo"))
        self.assertEqual(estado_visual(sessao(modo="livre"), "livre"), ("Estudando", F["turquesa"], "andamento"))
        self.assertEqual(estado_visual(sessao(), "pomodoro"), ("Foco", F["ciano_lum"], "andamento"))

    def test_ciclo(self):
        self.assertEqual(texto_ciclo({"atual": 2, "total": 4}), "Sessão 2 de 4")


if __name__ == "__main__":
    unittest.main()
