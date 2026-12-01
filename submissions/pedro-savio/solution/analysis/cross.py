import sys, pandas as pd, numpy as np
pd.set_option("display.width",200); pd.set_option("display.max_rows",100)
d = sys.argv[1]
p = pd.read_csv(f"{d}/sales_pipeline.csv", parse_dates=["engage_date","close_date"])
a = pd.read_csv(f"{d}/accounts.csv"); t = pd.read_csv(f"{d}/sales_teams.csv"); pr = pd.read_csv(f"{d}/products.csv")
p["product"] = p["product"].replace({"GTXPro":"GTX Pro"})
a["sector"] = a.sector.replace({"technolgy":"technology"})
df = p.merge(pr,on="product",how="left").merge(t,on="sales_agent",how="left").merge(a,on="account",how="left")
df["cycle_days"] = (df.close_date-df.engage_date).dt.days
df["won"] = (df.deal_stage=="Won").astype(float).where(df.deal_stage.isin(["Won","Lost"]))
c = df[df.deal_stage.isin(["Won","Lost"])].copy()
print("account nulo por stage:\n", df.groupby("deal_stage").account.apply(lambda s:s.isna().sum()))
print("\nWIN RATE GLOBAL: %.1f%% (%d fechados)" % (c.won.mean()*100, len(c)))
def tab(col, minn=0):
    g = c.groupby(col).agg(n=("won","size"), win=("won","mean"), receita=("close_value","sum"),
        ticket=("close_value", lambda s: s[s>0].mean()), ciclo_won=("cycle_days", lambda s: s[c.loc[s.index,"won"]==1].mean()))
    g["win"]=(g.win*100).round(1); g["ticket"]=g.ticket.round(0); g["ciclo_won"]=g.ciclo_won.round(1)
    g["rev_por_deal_fechado"]=(g.receita/g.n).round(0)
    print(f"\n== {col}"); print(g[g.n>=minn].sort_values("win",ascending=False))
for col in ["product","series","sector","regional_office","manager","office_location"]: tab(col)
tab("sales_agent")
print("\nCICLO (dias engage->close):"); print(c.groupby("deal_stage").cycle_days.describe().round(1))
print("\nciclo Won por produto:"); print(c[c.won==1].groupby("product").cycle_days.agg(["mean","median"]).round(1))
c["conta_nula"]=c.account.isna(); print("\nwin rate conta nula vs preenchida:"); print(c.groupby("conta_nula").won.agg(["size","mean"]))
