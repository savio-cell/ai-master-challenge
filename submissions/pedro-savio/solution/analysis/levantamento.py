import sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore"); pd.set_option("display.width",200)
d=sys.argv[1]
p=pd.read_csv(f"{d}/sales_pipeline.csv",parse_dates=["engage_date","close_date"]); pr=pd.read_csv(f"{d}/products.csv"); t=pd.read_csv(f"{d}/sales_teams.csv")
p["product"]=p["product"].replace({"GTXPro":"GTX Pro"}); df=p.merge(pr,on="product").merge(t,on="sales_agent"); df["cycle"]=(df.close_date-df.engage_date).dt.days
REF=pd.Timestamp("2017-12-31")
print("== BASE: deals por stage:",df.deal_stage.value_counts().to_dict())
cl=df[df.deal_stage.isin(["Won","Lost"])]; W=df[df.deal_stage=="Won"]; L=df[df.deal_stage=="Lost"]
print("\n== 1. TEMPO DE FECHAMENTO (close_date - engage_date, em dias)")
print(f"  Todos fechados: media {cl.cycle.mean():.1f} | mediana {cl.cycle.median():.0f}")
print(f"  Won:  media {W.cycle.mean():.1f} | mediana {W.cycle.median():.0f}   Lost: media {L.cycle.mean():.1f} | mediana {L.cycle.median():.0f}")
co=df[(df.engage_date>="2017-04-01")&(df.engage_date<="2017-06-30")]; cW=co[co.deal_stage=="Won"]
print(f"  Won na coorte COMPLETA Abr-Jun/17 (sem vies de selecao): n={len(cW)} media {cW.cycle.mean():.1f} | mediana {cW.cycle.median():.0f} | p25 {cW.cycle.quantile(.25):.0f} p75 {cW.cycle.quantile(.75):.0f}")
print(f"  Won ate 20d: {(W.cycle<=20).mean()*100:.0f}% | 21-60d: {((W.cycle>20)&(W.cycle<=60)).mean()*100:.0f}% | 61-138d: {(W.cycle>60).mean()*100:.0f}%")
print("  Won por produto (coorte completa) media/mediana:"); print(cW.groupby("product").cycle.agg(["size","mean","median"]).round(1).to_string())
print("\n== 2. TAXAS DE GANHO")
print(f"  Won/(Won+Lost), todos fechados: {len(W)/len(cl)*100:.1f}%")
for nm,a,b in [("Abr-Jun/17","2017-04-01","2017-06-30")]:
    c=df[(df.engage_date>=a)&(df.engage_date<=b)]; print(f"  Coorte {nm}: engajados={len(c)} Won={(c.deal_stage=='Won').sum()} ({(c.deal_stage=='Won').mean()*100:.1f}%) Lost={(c.deal_stage=='Lost').sum()} ({(c.deal_stage=='Lost').mean()*100:.1f}%) NUNCA FECHARAM={(c.deal_stage=='Engaging').sum()} ({(c.deal_stage=='Engaging').mean()*100:.1f}%)")
print("\n== 3. 'AINDA FECHAM' — definicao operacional, exemplos")
cl_c=co[co.deal_stage.isin(["Won","Lost"])]; stuck=(co.deal_stage=="Engaging").sum()
for x in [30,60,90,120]:
    later=cl_c[cl_c.cycle>x]; w=(later.deal_stage=="Won").sum(); l=(later.deal_stage=="Lost").sum(); op=stuck+len(later)
    print(f"  Idade {x:3d}d: abertos(em Engaging) naquele dia={op} = {len(later)} que fecham depois (Won {w} + Lost {l}) + {stuck} que nunca fecham | P(fechar)={len(later)/op*100:.1f}% P(ganhar)={w/op*100:.1f}% P(perder)={l/op*100:.1f}% P(nunca fechar)={stuck/op*100:.1f}%")
print("\n== 3b. A curva muda com o PRECO do produto? (coorte Abr-Jun)")
co=co.assign(alto=co.sales_price>=3393)
for nome,g in co.groupby("alto"):
    gc=g[g.deal_stage.isin(["Won","Lost"])]; s=(g.deal_stage=="Engaging").sum(); out=[]
    for x in [30,60,90,105,120]:
        later=gc[gc.cycle>x]; op=s+len(later); out.append(f"{x}d: fecha {len(later)/op*100:.0f}% ganha {(later.deal_stage=='Won').sum()/op*100:.0f}%")
    print(f"  {'alto (>=3393)' if nome else 'baixo (<3393)'} n={len(g)} travados={s/len(g)*100:.0f}% | "+" | ".join(out))
print("\n== 4. PRODUTO")
g=W.groupby("product").agg(won=("close_value","size"),receita=("close_value","sum"),ticket=("close_value","mean")); g["pct_receita"]=(g.receita/g.receita.sum()*100).round(1); print(g.sort_values("receita",ascending=False).round(0).to_string())
print("\n== 5. PIPELINE ABERTO (ref 31/12/2017)")
o=df[df.deal_stage=="Engaging"].copy(); o["idade"]=(REF-o.engage_date).dt.days
for nm,lo,hi in [("0-60",-1,60),("61-90",60,90),("91-120",90,120),("121-138",120,138),(">138",138,999)]:
    s=o[(o.idade>lo)&(o.idade<=hi)]; print(f"  {nm:8s} deals={len(s):4d} valor_tabela=${s.sales_price.sum():>10,.0f}")
print(f"  Prospecting: {(df.deal_stage=='Prospecting').sum()} deals, valor_tabela=${df[df.deal_stage=='Prospecting'].sales_price.sum():,.0f}")
print("\n== 6. VENDEDOR: abertos vivos (<=120d) + prospecting por vendedor (carga) e win rate bruto vs n"); 
live=o[o.idade<=120].groupby("sales_agent").size().rename("vivos"); pro=df[df.deal_stage=="Prospecting"].groupby("sales_agent").size().rename("prospecting")
x=pd.concat([live,pro],axis=1).fillna(0).astype(int); x["total"]=x.sum(axis=1); print(x.sort_values("total",ascending=False).head(8).to_string()); print("  ... mediana de deals vivos+prospecting por vendedor:",int(x.total.median()),"| agentes cadastrados sem nada:",len(set(t.sales_agent)-set(x.index)))
