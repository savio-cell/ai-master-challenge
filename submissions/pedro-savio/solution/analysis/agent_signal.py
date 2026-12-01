import sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from scipy.stats import pearsonr
from sklearn.metrics import roc_auc_score
pd.set_option("display.width",200)
d=sys.argv[1]
p=pd.read_csv(f"{d}/sales_pipeline.csv",parse_dates=["engage_date","close_date"])
c=p[p.deal_stage.isin(["Won","Lost"])].copy(); c["won"]=(c.deal_stage=="Won").astype(int); c["cycle"]=(c.close_date-c.engage_date).dt.days
mid=c.engage_date.median(); c["half"]=np.where(c.engage_date<=mid,"H1","H2")
# 1) tamanho real do efeito: Bayes empirico (metodo dos momentos) na amostra toda
g=c.groupby("sales_agent").won.agg(["sum","size"]); g["p"]=g["sum"]/g["size"]; mu=c.won.mean()
obs_var=np.average((g.p-mu)**2,weights=g["size"]); samp_var=np.average(mu*(1-mu)/g["size"],weights=g["size"])
tau2=max(obs_var-samp_var,0); print(f"win global {mu:.3f} | SD observada entre agentes {obs_var**.5*100:.1f} pts | SD esperada so por acaso {samp_var**.5*100:.1f} pts | SD REAL estimada (tau) {tau2**.5*100:.1f} pts")
g["shrunk"]=(g["size"]*g.p+(mu*(1-mu)/tau2 if tau2>0 else 1e9)*mu)/(g["size"]+(mu*(1-mu)/tau2 if tau2>0 else 1e9)) if tau2>0 else mu
g["ic95_acaso"]=1.96*np.sqrt(mu*(1-mu)/g["size"])
print("\nRANKING agentes: bruto vs ajustado (encolhido p/ media)"); print((g[["size","p","shrunk"]].assign(p=lambda x:(x.p*100).round(1),shrunk=lambda x:(x.shrunk*100).round(1))).sort_values("shrunk",ascending=False).rename(columns={"p":"win_bruto%","shrunk":"win_ajustado%"}).to_string())
# 2) previsao fora da amostra: win rate de H1 prediz resultado de H2?
h1=c[c.half=="H1"].groupby("sales_agent").won.agg(["sum","size"]); k=20
h1["est"]=(h1["sum"]+k*mu)/(h1["size"]+k); h2=c[c.half=="H2"].copy(); h2["est"]=h2.sales_agent.map(h1.est)
print(f"\nAUC (win rate do agente em H1 -> resultado individual dos deals em H2): {roc_auc_score(h2.won,h2.est):.3f}")
top=h1.est.rank(pct=True); top_agents=top[top>=0.67].index; bot=top[top<=0.33].index
for nm,ag in [("TOP 1/3 agentes em H1",top_agents),("BASE 1/3 agentes em H1",bot)]:
    s=h2[h2.sales_agent.isin(ag)]; print(f"  {nm}: win em H2 = {s.won.mean()*100:.1f}% (n={len(s)})")
# 3) outras metricas do agente sao estaveis?
print("\nEstabilidade entre metades (r) | > 0.30 supera acaso (p95 de permutacao ~0.30):")
w=c[c.won==1]
for nm,col,df_ in [("ticket medio Won (valor)","close_value",w),("ciclo medio Won (dias)","cycle",w)]:
    x=df_.groupby(["sales_agent","half"])[col].agg(["mean","size"]).unstack("half"); x=x[(x[("size","H1")]>=15)&(x[("size","H2")]>=15)]
    r,pv=pearsonr(x[("mean","H1")],x[("mean","H2")]); print(f"  {nm:28s} r={r:+.2f} p={pv:.3f} (n agentes={len(x)})")
