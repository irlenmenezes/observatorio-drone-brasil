# -*- coding: utf-8 -*-
"""Faixas de peso do SISANT (27/12/2026).

Até a versão 2026.11.1.3 a faixa "Ate 250 g" contava só quem declara MENOS de 250 g (p < 0,25),
e "Acima de 25 kg" incluía quem declara 25 kg exatos. As contagens estavam certas; os nomes, não.
Aqui ficam os nomes corretos e a quantidade com 250 g exatos, que faltava para responder
"quantos drones têm até 250 g", o corte que a ANAC usa (RBAC 100, 100.1(e): "até 250 g").

normaliza() conserta em memória as edições antigas; os arquivos originais não são regravados.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).parent
CACHE = HERE / "obs-peso-250.json"  # {base: quantos declaram 250 g exatos}
LEVE, MEDIA, GRANDE, PESADA = "Abaixo de 250 g", "250 g a 2 kg", "2 a 25 kg", "25 kg ou mais"
NOMES_ANTIGOS = {"Ate 250 g": LEVE, "Acima de 25 kg": PESADA}


def faixa(p):
    return LEVE if p < 0.25 else MEDIA if p < 2 else GRANDE if p < 25 else PESADA


def le_peso(bruto):
    try:
        return float((bruto or "0").replace(",", "."))
    except ValueError:
        return 0.0


def renomeia(faixas):
    return {NOMES_ANTIGOS.get(k, k): v for k, v in faixas.items()}


def exatos_da_base(base):
    """Quantos registros da base declaram 250 g exatos; None se não houver o CSV nem o cache."""
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if base not in cache:
        arq = HERE / "snapshots" / f"SISANT_{base}.csv"
        if not arq.exists():
            return None
        with open(arq, encoding="utf-8-sig", errors="replace") as f:
            if "CODIGO_AERONAVE" in f.readline():
                f.seek(0)
            cache[base] = sum(1 for r in csv.DictReader(f, delimiter=";")
                              if le_peso(r.get("PESO_MAXIMO_DECOLAGEM_KG")) == 0.25)
        CACHE.write_text(json.dumps(dict(sorted(cache.items())), indent=1), encoding="utf-8", newline="\n")
    return cache[base]


def normaliza(ed):
    """Edição com os nomes corretos e, quando dá para saber, peso_250g_exatos e peso_ate_250g."""
    ed = dict(ed)
    ed["peso"] = renomeia(ed["peso"])
    if "peso_250g_exatos" not in ed:
        n = exatos_da_base(ed["meta"]["data_base"])
        if n is not None:
            ed["peso_250g_exatos"] = n
    if "peso_250g_exatos" in ed:
        ed["peso_ate_250g"] = ed["peso"][LEVE] + ed["peso_250g_exatos"]
    return ed
