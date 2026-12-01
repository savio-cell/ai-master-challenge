import sys, pandas as pd, numpy as np
from scipy.stats import chi2_contingency
pd.set_option("display.width",200); pd.set_option("display.max_rows",100)
d = sys.argv[1]
p = pd.read_csv(f"{d}/sales_pipeline.csv", parse_dates=["engage_date","close_date"])
a = pd.read_csv(f"{d}/accounts.csv"); t = pd.read_csv(f"{d}/sales_teams.csv"); pr = pd.read_csv(f"{d}/products.csv")
p["product"]=p["product"].replace({"GTXPro":"GTX Pro"}); a["sector"]=a.sector.replace({"technolgy":"technology"})
df = p.merge(pr,on="product").merge(t,on="sales_agent").merge(a,on="account",how="left")
df["cycle"]=(df.close_date-df.engage_date).dt.days
c = df[df.deal_stage.isin(["Won","Lost"])].copy(); c["won"]=(c.deal_stage=="Won").astype(int)
c["rev_bin"]=pd.qcut(c.revenue,4,labels=["Q1 menor","Q2","Q3","Q4 maior"]); c["emp_bin"]=pd.qcut(c.employees,4,labels=["Q1 menor","Q2","Q3","Q4 maior"])
c["us"]=np.where(c.office_location=="United States","US","Fora US"); c["age"]=2017-c.year_established
c["age_bin"]=pd.qcut(c.age,4,labels=["Q1 nova","Q2","Q3","Q4 antiga"]); c["month"]=c.engage_date.dt.to_period("Q").astype(str)
print("SIGNIFICANCIA (qui-quadrado win ~ dimensao). p<0.05 = sinal real")
for col in ["product","series","sector","regional_office","manager","sales_agent","office_location","us","rev_bin","emp_bin","age_bin","month"]:
    ct=pd.crosstab(c[col],c.won); chi,pv,_,_=chi2_contingency(ct); print(f"  {col:16s} p={pv:.4f}  niveis={len(ct)}  spread win={ct[1].div(ct.sum(1)).max()-ct[1].div(ct.sum(1)).min():.3f}")
for col in ["rev_bin","emp_bin","age_bin","us","month"]:
    g=c.groupby(col,observed=True).agg(n=("won","size"),win=("won","mean"),ticket=("close_value",lambda s:s[s>0].mean())).round(3); print(f"\n== {col}"); print(g)
print("\n== setor: ticket medio Won e receita total"); print(c[c.won==1].groupby("sector").close_value.agg(["count","mean","sum"]).round(0).sort_values("sum",ascending=False))
print("\n== P(Won | ciclo > X dias): sobrevivencia. Quanto mais tempo aberto, menor a chance?")
for x in [0,7,14,30,45,60,90,120]:
    s=c[c.cycle>x]; print(f"  ciclo>{x:3d}d  n={len(s):5d}  win={s.won.mean():.3f}")
print("\n== ciclo bimodal: histograma Won vs Lost (faixas de 15d)")
print(pd.crosstab(pd.cut(c.cycle,[0,7,14,30,45,60,75,90,105,140]),c.deal_stage))
ref=max(df.close_date.max(),df.engage_date.max()); print("\nDATA REF (max data no dataset):",ref.date())
o=df[df.deal_stage.isin(["Engaging","Prospecting"])].copy(); o["idade"]=(ref-o.engage_date).dt.days
print("\nABERTOS idade (dias desde engage):"); print(o[o.deal_stage=="Engaging"].idade.describe().round(1))
print(pd.cut(o[o.deal_stage=="Engaging"].idade,[-1,14,30,60,90,140,200,400,800]).value_counts().sort_index())
print("\nabertos: conta nula por stage | produto:"); print(o.groupby("deal_stage").agg(n=("opportunity_id","size"),sem_conta=("account",lambda s:s.isna().sum()),valor_potencial=("sales_price","sum")))
print("\nagentes sem deals no pipeline:", set(t.sales_agent)-set(p.sales_agent))
