import sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from scipy.stats import chi2_contingency, spearmanr, kruskal
pd.set_option("display.width",220); pd.set_option("display.max_rows",80)
d=sys.argv[1]
p=pd.read_csv(f"{d}/sales_pipeline.csv",parse_dates=["engage_date","close_date"])
a=pd.read_csv(f"{d}/accounts.csv"); pr=pd.read_csv(f"{d}/products.csv"); t=pd.read_csv(f"{d}/sales_teams.csv")
p["product"]=p["product"].replace({"GTXPro":"GTX Pro"}); a["sector"]=a.sector.replace({"technolgy":"technology"})
df=p.merge(pr,on="product").merge(t,on="sales_agent").merge(a,on="account",how="left"); df["cycle"]=(df.close_date-df.engage_date).dt.days
print("1) CURVA DE 'AINDA FECHA?' por idade — coorte com seguimento completo (engaged Abr-Jun/17, >=184d de observacao)")
for nome,ini,fim in [("Abr-Jun/17","2017-04-01","2017-06-30"),("Abr-Jul/17 (sensib.)","2017-04-01","2017-07-31")]:
    co=df[(df.engage_date>=ini)&(df.engage_date<=fim)&(df.deal_stage!="Prospecting")]; stuck=(co.deal_stage=="Engaging").sum(); cl=co[co.deal_stage!="Engaging"]
    print(f"\n  {nome}: N={len(co)} | Won={ (co.deal_stage=='Won').sum()} Lost={(co.deal_stage=='Lost').sum()} | travados(abertos p/ sempre)={stuck} ({stuck/len(co)*100:.1f}%)")
    rows=[]
    for x in [0,14,30,45,60,75,90,105,120,130,138]:
        later=cl[cl.cycle>x]; open_x=stuck+len(later); rows.append((x,open_x,len(later),len(later)/open_x*100,(later.deal_stage=="Won").sum()/open_x*100))
    r=pd.DataFrame(rows,columns=["idade_d","abertos_nessa_idade","fecham_depois","P(fechar)%","P(ganhar)%"]).round(1); print(r.to_string(index=False))
print("\n2) DESFECHO em 3 classes (Won/Lost/Travado) — coorte Abr-Jun/17: algum atributo muda o risco de TRAVAR?")
co=df[(df.engage_date>="2017-04-01")&(df.engage_date<="2017-06-30")&(df.deal_stage!="Prospecting")].copy(); co["y"]=co.deal_stage
co["rev_bin"]=pd.qcut(co.revenue,4,labels=["Q1","Q2","Q3","Q4"]); co["emp_bin"]=pd.qcut(co.employees,4,labels=["Q1","Q2","Q3","Q4"])
co["preco_bin"]=pd.cut(co.sales_price,[0,100,1200,3500,6000,30000],labels=["<=55","550-1096","3393","4821-5482","26768"])
for col in ["product","preco_bin","sales_agent","manager","regional_office","sector","rev_bin","emp_bin"]:
    ct=pd.crosstab(co[col],co.y); chi,pv,_,_=chi2_contingency(ct); tr=ct["Engaging"]/ct.sum(axis=1); print(f"  {col:16s} p={pv:.3f}  % travado min {tr.min()*100:.1f}% / max {tr.max()*100:.1f}%")
print("\n3) Tamanho da conta muda o PRODUTO/valor? (todos os deals, incl. abertos)")
df["rev_bin"]=pd.qcut(df.revenue,4,labels=["Q1","Q2","Q3","Q4"]); df["emp_bin"]=pd.qcut(df.employees,4,labels=["Q1","Q2","Q3","Q4"])
for col in ["rev_bin","emp_bin","sector","office_location"]:
    ok=df[df[col].notna()]; ct=pd.crosstab(ok[col],ok["product"]); print(f"  mix de produto ~ {col:15s} p={chi2_contingency(ct)[1]:.3f}")
ok=df[df.revenue.notna()]; print("  Spearman preco_tabela x log(receita conta): rho=%.3f p=%.3f"%spearmanr(ok.sales_price,np.log(ok.revenue))[:2]); print("  Spearman preco_tabela x funcionarios: rho=%.3f p=%.3f"%spearmanr(ok.sales_price,ok.employees)[:2])
print("  preco medio de tabela por quartil de receita:",ok.groupby("rev_bin",observed=True).sales_price.mean().round(0).to_dict())
print("\n4) Preco de tabela (valor) por produto vs tiers naturais:"); print(pr.sort_values("sales_price",ascending=False).to_string(index=False))
print("   deals ABERTOS vivos+prospecting por produto (valor):"); ab=df[df.deal_stage.isin(["Engaging","Prospecting"])]; print(ab.groupby("product").agg(n=("opportunity_id","size"),valor=("sales_price","sum")).sort_values("valor",ascending=False).to_string())
