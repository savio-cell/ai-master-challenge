"""Quanta informação há por vendedor? Coorte oficial (mesma população do painel).
Uso: python3 -I analysis/amostra_vendedor.py <data_dir>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from leadscorer.data import load_tables
from leadscorer.curve import AgeCurve

t = load_tables(sys.argv[1]); c = AgeCurve.fit(t.pipeline); d = c.cohort_deals
def wilson(k, n, z=1.96):
    ph = k / n; den = 1 + z * z / n; ctr = (ph + z * z / (2 * n)) / den; h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return ctr - h, ctr + h
g = d.groupby("sales_agent").agg(n=("deal_stage", "size"), won=("deal_stage", lambda s: (s == "Won").sum()))
g["rate"] = g.won / g.n; lo_hi = [wilson(r.won, r.n) for r in g.itertuples()]
g["lo"] = [x[0] for x in lo_hi]; g["hi"] = [x[1] for x in lo_hi]; g["meia_largura_pp"] = (g.hi - g.lo) / 2 * 100
print(f"Vendedores: {len(g)} | deals por vendedor na coorte: min {g.n.min()}, mediana {int(g.n.median())}, max {g.n.max()}")
print(f"Taxa de ganho ponta a ponta por vendedor: min {g.rate.min():.1%}, max {g.rate.max():.1%} | empresa {d.deal_stage.eq('Won').mean():.1%}")
print(f"Meia-largura do IC95% por vendedor: {g.meia_largura_pp.min():.1f} a {g.meia_largura_pp.max():.1f} pp (mediana {g.meia_largura_pp.median():.1f})")
emp = d.deal_stage.eq('Won').mean()
print(f"Vendedores cujo IC95% exclui a média da empresa: {int(((g.lo > emp) | (g.hi < emp)).sum())} de {len(g)} (esperado só pelo acaso: ~{0.05 * len(g):.1f})")
w = d[d.deal_stage == "Won"].groupby("sales_agent").size()
print(f"Ganhos por vendedor: min {w.min()}, mediana {int(w.median())}, max {w.max()} (o tempo até ganhar usa só estes)")
# estabilidade: taxa de ganho em metades por data de entrada não existe no frame; usa paridade da ordem como split aleatório fixo
rng = np.random.default_rng(0); half = rng.random(len(d)) < .5
a = d[half].groupby("sales_agent").deal_stage.apply(lambda s: (s == "Won").mean()); b = d[~half].groupby("sales_agent").deal_stage.apply(lambda s: (s == "Won").mean())
print(f"Correlação da taxa de ganho entre duas metades aleatórias do mesmo vendedor: r = {np.corrcoef(a, b.reindex(a.index))[0, 1]:.2f} (r alto = diferença real e estável)")
