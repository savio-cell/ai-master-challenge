"""Por que o 'tempo médio de venda' oscilava? Mesma pergunta, populações e estatísticas diferentes.
Uso: python3 -I ciclo.py <pasta_dados>"""
import sys, warnings, numpy as np, pandas as pd
from scipy.stats import chi2_contingency
warnings.filterwarnings("ignore"); pd.set_option("display.width", 200)
d = sys.argv[1]; rng = np.random.default_rng(3)
p = pd.read_csv(f"{d}/sales_pipeline.csv", parse_dates=["engage_date", "close_date"]); pr = pd.read_csv(f"{d}/products.csv")
p["product"] = p["product"].replace({"GTXPro": "GTX Pro"}); p = p.merge(pr, on="product")
p["cycle"] = (p.close_date - p.engage_date).dt.days
won, lost = p[p.deal_stage == "Won"], p[p.deal_stage == "Lost"]; closed = p[p.deal_stage.isin(["Won", "Lost"])]
cut = lambda f, a, b: f[(f.engage_date >= a) & (f.engage_date <= b)]

print("1) TODOS os valores citados ate agora, com a POPULACAO de cada um")
rows = [("Won+Lost, dataset inteiro", closed), ("Won, dataset inteiro (truncado a esquerda)", won),
        ("Won, coorte Abr-Jun/17", cut(won, "2017-04-01", "2017-06-30")), ("Won, coorte Mar-Jun/17 (oficial)", cut(won, "2017-03-01", "2017-06-30")),
        ("Lost, coorte Mar-Jun/17", cut(lost, "2017-03-01", "2017-06-30"))]
t = pd.DataFrame([{"populacao": n, "n": len(f), "media": f.cycle.mean(), "mediana": f.cycle.median(), "ate_20d_%": (f.cycle <= 20).mean() * 100} for n, f in rows]).round(1)
print(t.to_string(index=False))

W = cut(won, "2017-03-01", "2017-06-30").cycle.to_numpy()
print("\n2) FORMA da distribuicao do ciclo de Won (coorte oficial): acumulado em cada dia")
for x in [7, 14, 20, 30, 40, 50, 57, 60, 70, 90, 120, 138]:
    print(f"   ate {x:3d}d: {(W <= x).mean() * 100:5.1f}%")
print("   -> entre 20 e 60 dias entra so ~%.0f%% dos Won: a mediana cai nessa zona rala." % ((W <= 60).mean() * 100 - (W <= 20).mean() * 100))
dens = lambda a, b: ((W > a) & (W <= b)).sum() / (b - a) / len(W) * 100
print(f"   densidade (% dos Won por dia): 1-20d={dens(0,20):.2f} | 21-60d={dens(20,60):.2f} | 61-138d={dens(60,138):.2f}")
print(f"   sensibilidade: cada 1 ponto % que sai do grupo rapido para o lento move a mediana ~{1/dens(20,60):.1f} dias")

print("\n3) INCERTEZA (bootstrap 2000x, coorte oficial): media vs mediana")
b = rng.choice(W, size=(2000, len(W)), replace=True); mm, md = b.mean(1), np.median(b, 1)
print(f"   media   {W.mean():.1f}  IC95% [{np.percentile(mm, 2.5):.1f}, {np.percentile(mm, 97.5):.1f}]  (largura {np.percentile(mm, 97.5) - np.percentile(mm, 2.5):.1f} d)")
print(f"   mediana {np.median(W):.1f}  IC95% [{np.percentile(md, 2.5):.1f}, {np.percentile(md, 97.5):.1f}]  (largura {np.percentile(md, 97.5) - np.percentile(md, 2.5):.1f} d)")

print("\n4) DOIS GRUPOS: tempo em cada um (Won, coorte oficial)")
fast, slow = W[W <= 20], W[W > 20]
print(f"   rapido (<=20d): {len(fast) / len(W) * 100:.1f}% dos Won | media {fast.mean():.1f}d")
print(f"   lento  (>20d):  {len(slow) / len(W) * 100:.1f}% dos Won | media {slow.mean():.1f}d | mediana {np.median(slow):.0f}d | p10-p90 {np.percentile(slow, 10):.0f}-{np.percentile(slow, 90):.0f}d")
print(f"   media geral = {len(fast) / len(W):.3f}*{fast.mean():.1f} + {len(slow) / len(W):.3f}*{slow.mean():.1f} = {W.mean():.1f}")

print("\n5) O grupo rapido e PREVISIVEL por atributo? (todos fechados, coorte oficial)")
c = cut(closed, "2017-03-01", "2017-06-30").copy(); c["rapido"] = (c.cycle <= 20).astype(int); c["won"] = (c.deal_stage == "Won").astype(int)
for col in ["product", "sales_agent", "account"]:
    ct = pd.crosstab(c[col], c.rapido); print(f"   rapido ~ {col:12s} p={chi2_contingency(ct)[1]:.3f}  (% rapido min {ct[1].div(ct.sum(1)).min() * 100:.0f} / max {ct[1].div(ct.sum(1)).max() * 100:.0f})")
print("   rapido entre Won vs Lost:", c.groupby("won").rapido.mean().round(3).to_dict(), "(0=Lost, 1=Won)")
print("   win rate dentro do grupo rapido: %.1f%% | lento: %.1f%%" % (c[c.rapido == 1].won.mean() * 100, c[c.rapido == 0].won.mean() * 100))
