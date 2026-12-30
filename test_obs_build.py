"""Rebuild offline from versioned aggregates, never from raw/contact data."""
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

BASE = Path(__file__).resolve().parent


class Pagina(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        atr = dict(attrs)
        if atr.get("id"):
            self.ids.append(atr["id"])
        if tag == "a" and atr.get("href", "").startswith("#"):
            self.links.append(atr["href"][1:])


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        for nome in ("obs_build.py", "obs_peso.py", "obs_agro_html.py", "obs-peso-250.json"):
            shutil.copy(BASE / nome, self.base / nome)
        shutil.copytree(BASE / "dados", self.base / "dados")
        eds = sorted((self.base / "dados").glob("observatorio-drone-brasil-*.json"))
        atual = eds[-1]
        self.d = json.loads(atual.read_text(encoding="utf-8"))
        self.data = self.d["meta"]["data_base"]
        self.agro = self.d.pop("agro", None)
        (self.base / "obs-drone.json").write_text(json.dumps(self.d), encoding="utf-8")
        if self.agro:
            (self.base / "obs-agro.json").write_text(json.dumps(self.agro), encoding="utf-8")
        diffs = sorted((self.base / "dados").glob(f"movimento-*-a-{self.data}.json"))
        if diffs:
            shutil.copy(diffs[-1], self.base / "obs-diff.json")
        for ed in eds[:-1]:
            da = json.loads(ed.read_text(encoding="utf-8"))
            ag = da.pop("agro", None)
            dia = da["meta"]["data_base"]
            (self.base / f"obs-drone-{dia}.json").write_text(json.dumps(da), encoding="utf-8")
            if ag:
                (self.base / f"obs-agro-{dia}.json").write_text(json.dumps(ag), encoding="utf-8")
        self.env = dict(os.environ, OBS_DESTINO=str(self.base / "site"), OBS_BOLETIM_OFFLINE="1")
        self.env.pop("OBS_SEM_AGRO", None)

    def build(self):
        result = subprocess.run([sys.executable, str(self.base / "obs_build.py")],
                                env=self.env, cwd=self.base, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.site = self.base / "site"
        self.html = (self.site / "index.html").read_text(encoding="utf-8")
        self.txt = (self.site / "llms.txt").read_text(encoding="utf-8-sig")

    def test_edition_and_export(self):
        self.build()
        self.assertIn("O Observatório em 60 segundos", self.html)
        self.assertIn("Central de imprensa", self.html)
        self.assertIn("link permanente para os dados", self.html)
        self.assertIn(f"dados/observatorio-drone-brasil-{self.data}.json", self.html)
        self.assertIn("borda inicial truncada", self.html)
        self.assertIn("peso em voo de até 250 g".replace(" de ", " "), self.html)
        self.assertIn("VLOS", self.html)
        self.assertIn("EVLOS", self.html)
        self.assertIn("Não é contagem de aeronaves únicas", self.html)
        self.assertIn("não permite classificar todos como profissionais", self.html)
        self.assertNotIn("de aumento em", self.html)
        self.assertNotIn("o ranking mostra o que está voando", self.html)
        self.assertIn("borda da janela", self.txt)
        self.assertIn("Comparar modelos desta edição", self.html)
        parser = Pagina()
        parser.feed(self.html)
        self.assertEqual(len(parser.ids), len(set(parser.ids)), "ids duplicados")
        self.assertFalse(set(parser.links) - set(parser.ids), "âncora sem destino")
        saida = json.loads((self.site / "observatorio-drone-brasil.json").read_text(encoding="utf-8"))
        self.assertEqual(saida["resumo"], self.d["resumo"])
        if self.agro:
            self.assertEqual(saida["agro"], self.agro)
            self.assertTrue((self.site / "csv" / "agro-estados.csv").exists())
            self.assertTrue((self.site / "csv" / "agro-municipios.csv").exists())
        with (self.site / "csv" / "serie-mensal.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual(rows[0]["qualidade_mes"], "borda da janela")
        self.assertEqual(rows[-1]["base_anac"], self.data)
        with (self.site / "csv" / "edicoes.csv").open(encoding="utf-8-sig", newline="") as f:
            edicoes = list(csv.DictReader(f, delimiter=";"))
        self.assertGreater(len(edicoes), 1)
        self.assertEqual(edicoes[-1]["data_base_da_edicao"], self.data)
        self.assertEqual(int(edicoes[-1]["registros_no_arquivo"]), self.d["resumo"]["total"])

    def test_without_optional_agro_and_diff(self):
        self.env["OBS_SEM_AGRO"] = "1"
        (self.base / "obs-diff.json").unlink(missing_ok=True)
        self.build()
        self.assertNotIn('href="#agro"', self.html)
        self.assertNotIn('href="#movimento"', self.html)
        self.assertNotIn("agro-estados.csv", self.html)
        self.assertFalse((self.site / "csv" / "agro-estados.csv").exists())
        self.assertIn("O Observatório em 60 segundos", self.html)
        parser = Pagina()
        parser.feed(self.html)
        self.assertFalse(set(parser.links) - set(parser.ids), "âncora sem destino")


if __name__ == "__main__":
    unittest.main()
