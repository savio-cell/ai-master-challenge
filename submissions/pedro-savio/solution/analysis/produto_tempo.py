"""O produto muda o tempo de venda? Won da coorte oficial (engage 2017-03-01 a 2017-06-30).
Uso: python3 -I analysis/produto_tempo.py <data_dir>   (usa scipy; o painel não precisa dele)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from scipy import stats
from leadscorer.data import load_tables
from leadscorer.curve import AgeCurve

t = load_tables(sys.argv[1]); c = AgeCurve.fit(t.pipeline)
w = pd.DataFrame({"cyc": c.won_cycles, "product": c.won_products})
big = w.groupby("product").cyc.transform("size") >= 30
print("Won por produto:", w.groupby("product").size().to_dict())
x = w[big]
print("Kruskal-Wallis (produtos com >=30 ganhos): p =", round(stats.kruskal(*[g.cyc for _, g in x.groupby("product")]).pvalue, 3))
ct = pd.crosstab(x["product"], x.cyc <= 20)
print("Qui-quadrado rápido/lento: p =", round(stats.chi2_contingency(ct)[1], 3))
print("Médias por produto:", x.groupby("product").cyc.mean().round(1).to_dict())
# estabilidade: metades por ordem de engajamento não existe em won_cycles; refaz pelo pipeline
p = t.pipeline; p = p[(p.deal_stage == "Won") & (p.engage_date >= "2017-03-01") & (p.engage_date <= "2017-06-30")].copy()
p["cyc"] = (p.close_date - p.engage_date).dt.days
p = p[p["product"].isin(x["product"].unique())]
a = p[p.engage_date < "2017-05-01"].groupby("product").cyc.mean(); b = p[p.engage_date >= "2017-05-01"].groupby("product").cyc.mean()
print("Estabilidade entre metades (mar–abr vs mai–jun): r =", round(float(np.corrcoef(a, b.reindex(a.index))[0, 1]), 2))
