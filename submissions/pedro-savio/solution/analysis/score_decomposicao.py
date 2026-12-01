"""De onde vem o score? Quanto é preço e quanto é chance (idade). Uso: python3 -I analysis/score_decomposicao.py <data_dir>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import date
import numpy as np
from scipy import stats
from leadscorer.data import load_tables
from leadscorer.scoring import LeadScorer, rank_open_deals

t = load_tables(sys.argv[1]); sc = LeadScorer.from_tables(t)
df = rank_open_deals(t, sc, date(2017, 12, 31)); live = df[(df.deal_stage == "Engaging") & df.status.isin(["saudavel", "em_risco"])]
print(f"Deals vivos (saudável + em risco): {len(live)} | tiers: {live.tier.value_counts().to_dict()}")
print("Spearman score x preço de tabela:", round(stats.spearmanr(live.score, live.price)[0], 2), "| x chance de ganhar:", round(stats.spearmanr(live.score, live.p_win)[0], 2), "| x idade:", round(stats.spearmanr(live.score, live.age_days)[0], 2))
lp, lw = np.log(live.price), np.log(live.p_win.clip(lower=1e-3))
print("Variação do log(valor esperado) explicada pelo preço:", f"{lp.var() / (lp + lw).var():.0%}", "| pela chance (idade):", f"{lw.var() / (lp + lw).var():.0%}")
print("Preço de tabela: US$", t.prices["MG Special"], "a US$", t.prices["GTK 500"], f"(razão {t.prices['GTK 500'] / t.prices['MG Special']:.0f}x) | chance entre vivos: {live.p_win.min():.0%} a {live.p_win.max():.0%} (razão {live.p_win.max() / live.p_win.min():.1f}x)")
print("Score médio por produto (vivos):", live.groupby("product").score.mean().round(0).to_dict())
print("Tier A por produto:", live[live.tier == "A"].groupby("product").size().to_dict(), "| Tier A com deal em risco:", int(((live.tier == "A") & (live.status == "em_risco")).sum()))
for prod in ("MG Special", "GTX Basic", "GTX Pro", "GTX Plus Pro"):
    r = sc.score(prod, "Engaging", date(2017, 12, 31), engage_date=date(2017, 12, 31)); print(f"Deal novo {prod}: chance {r['p_win']:.0%}, valor esperado US$ {r['expected_value']:.0f}, score {r['score']:.0f}")
