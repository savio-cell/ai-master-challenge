"""Afinidades: (1) faturamento/porte da conta -> produto; (2) historico da conta -> produto;
(3) vendedor -> produto (mix de volume e win rate). Uso: python3 -I affinity.py <pasta_dados>"""
import sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from scipy.stats import chi2_contingency, pearsonr
pd.set_option("display.width",200)
d=sys.argv[1]; rng=np.random.default_rng(7)
p=pd.read_csv(f"{d}/sales_pipeline.csv",parse_dates=["engage_date","close_date"]); a=pd.read_csv(f"{d}/accounts.csv"); pr=pd.read_csv(f"{d}/products.csv")
p["product"]=p["product"].replace({"GTXPro":"GTX Pro"}); df=p.merge(pr,on="product").merge(a,on="account",how="left")
df["alto"]=(df.sales_price>=3393).astype(int); df["prospecting"]=df.deal_stage.eq("Prospecting")
def cramer(ct):
    chi=chi2_contingency(ct)[0]; n=ct.values.sum(); return (chi/(n*(min(ct.shape)-1)))**.5
print("Deals com conta:",df.account.notna().sum(),"de",len(df)," | sem conta (excluidos abaixo):",df.account.isna().sum())
x=df[df.account.notna()].copy(); x["rev_q"]=pd.qcut(x.revenue,4,labels=["Q1 menor","Q2","Q3","Q4 maior"]); x["emp_q"]=pd.qcut(x.employees,4,labels=["Q1 menor","Q2","Q3","Q4 maior"])
print("\n== 1. FATURAMENTO DA CONTA -> PRODUTO (so deals com conta; mix de produto e preco)")
for col in ["rev_q","emp_q"]:
    ct=pd.crosstab(x[col],x["product"]); print(f"  {col}: p={chi2_contingency(ct)[1]:.4f} | Cramer V={cramer(ct):.3f}  (V<0.1 = efeito desprezivel)")
print(x.groupby("rev_q",observed=True).agg(n=("alto","size"),pct_produto_alto=("alto","mean"),preco_medio=("sales_price","mean")).assign(pct_produto_alto=lambda t:(t.pct_produto_alto*100).round(1),preco_medio=lambda t:t.preco_medio.round(0)).to_string())
print("  mix % por quartil de receita:"); print((pd.crosstab(x.rev_q,x["product"],normalize="index")*100).round(1).to_string())
x["half"]=np.where(x.engage_date.fillna(x.engage_date.median())<=x.engage_date.median(),"H1","H2")
g=x.groupby(["rev_q","half"],observed=True).alto.mean().unstack().round(3); print("  % produto alto por quartil, H1 vs H2 (estavel?):"); print(g.to_string())
print("\n== 2. HISTORICO DA CONTA -> PRODUTO (a conta tem 'produto preferido'?)")
ct=pd.crosstab(x.account,x["product"]); print(f"  conta x produto: p={chi2_contingency(ct)[1]:.4f} | Cramer V={cramer(ct):.3f}")
h1=x[x.half=="H1"]; h2=x[x.half=="H2"]; top1=h1.groupby("account")["product"].agg(lambda s:s.value_counts().idxmax()); glob=h1["product"].value_counts().idxmax()
acc=(h2.account.map(top1)==h2["product"]).mean(); base=(h2["product"]==glob).mean()
print(f"  acerto do produto mais comprado pela conta em H1 prevendo H2: {acc*100:.1f}% | baseline (produto mais comum global '{glob}'): {base*100:.1f}%")
print("\n== 3. VENDEDOR x PRODUTO: afinidade de VOLUME (mix) e de RESULTADO (win rate)")
m=df[~df.prospecting].copy(); m["half"]=np.where(m.engage_date<=m.engage_date.median(),"H1","H2")
ct=pd.crosstab(m.sales_agent,m["product"]); print(f"  mix de produto por vendedor: p={chi2_contingency(ct)[1]:.4f} | Cramer V={cramer(ct):.3f}")
def cells(frame):
    return frame.groupby(["sales_agent","product"]).size()
sh=lambda f:(pd.crosstab(f.sales_agent,f["product"],normalize="index")).stack()
s1,s2=sh(m[m.half=="H1"]),sh(m[m.half=="H2"]); j=pd.concat([s1,s2],axis=1,keys=["h1","h2"]).dropna(); r,pv=pearsonr(j.h1,j.h2)
sims=[]
for _ in range(200):
    mm=m.assign(product=rng.permutation(m["product"].values)); a1,a2=sh(mm[mm.half=="H1"]),sh(mm[mm.half=="H2"]); jj=pd.concat([a1,a2],axis=1,keys=["h1","h2"]).dropna(); sims.append(pearsonr(jj.h1,jj.h2)[0])
print(f"  estabilidade do mix vendedor x produto (H1->H2): r={r:+.2f} | acaso p95={np.percentile(sims,95):+.2f}")
c=m[m.deal_stage.isin(["Won","Lost"])].copy(); c["won"]=(c.deal_stage=="Won").astype(int)
w=c.groupby(["sales_agent","product","half"]).won.agg(["mean","size"]).unstack("half"); w=w[(w[("size","H1")]>=15)&(w[("size","H2")]>=15)]
r2,pv2=pearsonr(w[("mean","H1")],w[("mean","H2")]); print(f"  estabilidade do WIN RATE vendedor x produto (celulas n>=15 nas 2 metades, {len(w)} celulas): r={r2:+.2f} (p={pv2:.3f})")
sims=[]
for _ in range(300):
    cc=c.assign(won=rng.permutation(c.won.values)); ww=cc.groupby(["sales_agent","product","half"]).won.agg(["mean","size"]).unstack("half"); ww=ww[(ww[("size","H1")]>=15)&(ww[("size","H2")]>=15)]; sims.append(pearsonr(ww[("mean","H1")],ww[("mean","H2")])[0])
print(f"     acaso p95={np.percentile(sims,95):+.2f}")
print("\n  Quem mais vende produto ALTO (>=3393) em % do volume (n>=100 deals, top/bottom 5):")
v=m.groupby("sales_agent").agg(n=("alto","size"),pct_alto=("alto","mean")); v=v[v.n>=100].sort_values("pct_alto"); print(pd.concat([v.head(5),v.tail(5)]).assign(pct_alto=lambda t:(t.pct_alto*100).round(1)).to_string())
ct=pd.crosstab(m.sales_agent,m.alto); print(f"  vendedor x (alto/baixo): p={chi2_contingency(ct)[1]:.4f} | Cramer V={cramer(ct):.3f}")
