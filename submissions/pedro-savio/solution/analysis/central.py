"""Região Central: de onde vem o pico de deals abertos de julho/2017 e os vendedores com 0% de travados?
Uso: python3 -I analysis/central.py <data_dir>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from leadscorer.data import load_tables

t = load_tables(sys.argv[1])
p = t.pipeline.merge(t.teams, on="sales_agent", how="left")
p = p[p.deal_stage != "Prospecting"].copy()
p["mes"] = p.engage_date.dt.to_period("M")
eng = p[p.deal_stage == "Engaging"]
print("Deals em Engaging por região e mês de entrada:")
print(pd.crosstab(eng.mes, eng.regional_office).to_string())
c = p[p.regional_office == "Central"]
print("\nCentral: Engaging =", int((c.deal_stage == "Engaging").sum()), "| primeira entrada:", c[c.deal_stage == "Engaging"].engage_date.min().date(),
      "| meses com Engaging:", sorted({str(m) for m in c[c.deal_stage == "Engaging"].mes}))
for m in ("2017-07", "2017-08"):
    x = c[c.mes == m]; print(f"Central em {m}: {len(x)} deals, {int((x.deal_stage == 'Engaging').sum())} abertos ({(x.deal_stage == 'Engaging').mean():.0%})")
o = p[p.regional_office != "Central"]; print(f"Demais regiões: {int((o.deal_stage == 'Engaging').sum())} abertos de {len(o)} ({(o.deal_stage == 'Engaging').mean():.0%}), em todos os meses")
s = c.groupby("sales_agent").apply(lambda d: (d.deal_stage == "Engaging").mean()).round(3)
print("\nVendedores da Central com 0 abertos além de jul–ago: todos têm abertos só nesse período:",
      bool((c[c.deal_stage == "Engaging"].mes.astype(str).isin(["2017-07", "2017-08"])).all()))
