import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from organizador.ui.tema import calendario_visual, disciplinas_visual, tarefas_visual
from organizador.ui.tema.icones import ICONE_CADASTRO, ICONE_TIPO, arquivos

PASTA = Path(__file__).resolve().parent.parent / "src" / "organizador" / "ui" / "icones"
UI = PASTA.parent


class TestIcones(unittest.TestCase):
    def test_todo_icone_mapeado_existe_na_pasta(self):
        faltam = [n for n in arquivos() if not (PASTA / f"{n}.svg").exists()]
        self.assertEqual(faltam, [])
        self.assertTrue((PASTA / "LICENSE-Phosphor.txt").exists())  # MIT exige a licença junto

    def test_svgs_usam_currentcolor(self):  # é o que permite pintar o ícone na cor da paleta
        for n in arquivos():
            self.assertIn('fill="currentColor"', (PASTA / f"{n}.svg").read_text(encoding="utf-8"), n)

    def test_mapas_das_telas_apontam_para_o_phosphor(self):
        for chave in ICONE_TIPO:
            self.assertEqual(calendario_visual.estilo(chave)[2], ICONE_TIPO[chave])
        self.assertIs(tarefas_visual.ICONE_TIPO, ICONE_TIPO)
        self.assertEqual(set(disciplinas_visual.ICONES), set(ICONE_CADASTRO))

    def test_interface_sem_glifos_como_icone(self):
        """Ícones vêm de ui/icones; caracteres como ▤ ◷ ⚙ ✔ não são mais usados como ícone (a seta → em links continua)."""
        glifo = re.compile("[←-⇿⌀-⏿■-➿⬀-⯿∑‹›]")
        achados = []
        for p in UI.rglob("*.py"):
            for i, linha in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if any(c != "→" for c in glifo.findall(linha)):
                    achados.append(f"{p.relative_to(UI)}:{i}")
        self.assertEqual(achados, [])


if __name__ == "__main__":
    unittest.main()
