import sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from scipy.stats import pearsonr, chi2_contingency
pd.set_option("display.width",220); pd.set_option("display.max_rows",80)
d=sys.argv[1]; rng=np.random.default_rng(1)
p=pd.read_csv(f"{d}/sales_pipeline.csv",parse_dates=["engage_date","close_date"]); t=pd.read_csv(f"{d}/sales_teams.csv"); pr=pd.read_csv(f"{d}/products.csv")
p["product"]=p["product"].replace({"GTXPro":"GTX Pro"}); p=p.merge(pr,on="product").merge(t,on="sales_agent"); p=p[p.deal_stage!="Prospecting"].copy()
p["stuck"]=(p.deal_stage=="Engaging").astype(int); p["won"]=(p.deal_stage=="Won").astype(int)
A=p[(p.engage_date>="2017-04-01")&(p.engage_date<="2017-06-30")]; B=p[(p.engage_date>="2017-07-01")&(p.engage_date<="2017-08-15")]
print("Coorte A (Abr-Jun): N=%d travado=%.1f%% | Coorte B (1/Jul-15/Ago): N=%d travado=%.1f%%"%(len(A),A.stuck.mean()*100,len(B),B.stuck.mean()*100))
def stab(col,minn=15):
    ga=A.groupby(col).stuck.agg(["mean","size"]); gb=B.groupby(col).stuck.agg(["mean","size"]); g=ga.join(gb,lsuffix="_A",rsuffix="_B",how="inner"); g=g[(g.size_A>=minn)&(g.size_B>=minn)]
    r,pv=pearsonr(g.mean_A,g.mean_B); sims=[]
    for _ in range(300):
        pa=A.assign(stuck=rng.permutation(A.stuck.values)).groupby(col).stuck.mean(); pb=B.assign(stuck=rng.permutation(B.stuck.values)).groupby(col).stuck.mean(); j=pa.to_frame("a").join(pb.to_frame("b"),how="inner").dropna(); sims.append(pearsonr(j.a,j.b)[0])
    print(f"  {col:16s} unidades={len(g):2d}  r(A->B)={r:+.2f} (p={pv:.3f}) | acaso p95={np.percentile(sims,95):+.2f}")
    return g
print("\nESTABILIDADE do risco de travar entre coortes (efeito real se repete):")
for c in ["sales_agent","manager","regional_office","product"]: stab(c)
print("\nRISCO DE TRAVAR por regional/manager (coortes A+B juntas, so deals com >=138d de observacao):")
AB=pd.concat([A,B]); print(AB.groupby(["regional_office","manager"]).agg(n=("stuck","size"),travado=("stuck","mean"),won=("won","mean")).round(3).to_string())
print("\nPor vendedor (A+B): ordenado por % travado")
g=AB.groupby(["sales_agent","manager"]).agg(n=("stuck","size"),travado=("stuck","mean"),won_do_engajado=("won","mean")).round(3).sort_values("travado"); print(g.to_string())
print("\nWin 'de ponta a ponta' (Won / todos engajados, incl travados) A+B por produto:"); print(AB.groupby("product").agg(n=("won","size"),won=("won","mean"),travado=("stuck","mean")).round(3).to_string())
