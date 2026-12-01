import sys, warnings, itertools, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from scipy.stats import chi2_contingency, pearsonr, spearmanr
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
pd.set_option("display.width",200)
d=sys.argv[1]; rng=np.random.default_rng(0)
p=pd.read_csv(f"{d}/sales_pipeline.csv",parse_dates=["engage_date","close_date"])
a=pd.read_csv(f"{d}/accounts.csv");t=pd.read_csv(f"{d}/sales_teams.csv");pr=pd.read_csv(f"{d}/products.csv")
p["product"]=p["product"].replace({"GTXPro":"GTX Pro"});a["sector"]=a.sector.replace({"technolgy":"technology"})
df=p.merge(pr,on="product").merge(t,on="sales_agent").merge(a,on="account",how="left")
c=df[df.deal_stage.isin(["Won","Lost"])].copy().reset_index(drop=True); c["won"]=(c.deal_stage=="Won").astype(int)
c["acct_age"]=2017-c.year_established; c["eq"]=c.engage_date.dt.dayofweek; c["em"]=c.engage_date.dt.month
c["rev_bin"]=pd.qcut(c.revenue,4,labels=False).astype(str)
cat=["product","sales_agent","manager","regional_office","sector","office_location","account"]; num=["sales_price","revenue","employees","acct_age","eq","em"]
def auc_cv(model,X,y,seed=0):
    return roc_auc_score(y,cross_val_predict(model,X,y,cv=StratifiedKFold(5,shuffle=True,random_state=seed),method="predict_proba")[:,1])
pre=ColumnTransformer([("c",OneHotEncoder(handle_unknown="ignore",min_frequency=10),cat),("n",StandardScaler(),num)])
lr=make_pipeline(pre,LogisticRegression(C=0.1,max_iter=2000))
X=c[cat+num];y=c.won
print("== (a) ML: AUC (0.5 = nenhum sinal). Features SEM ciclo (vazaria o futuro)")
print(f"  Logistica 5-fold CV:          {auc_cv(lr,X,y):.3f}")
Xg=c[cat+num].copy()
for k in cat: Xg[k]=Xg[k].astype("category")
hgb=HistGradientBoostingClassifier(max_depth=3,learning_rate=0.05,max_iter=200,categorical_features="from_dtype",random_state=0)
print(f"  GradientBoosting 5-fold CV:   {auc_cv(hgb,Xg,y):.3f}")
cut=pd.Timestamp("2017-06-01"); tr=c.engage_date<cut; te=~tr
for nm,m,XX in [("Logistica",lr,X),("GradBoost",hgb,Xg)]:
    m.fit(XX[tr],y[tr]); pa=roc_auc_score(y[te],m.predict_proba(XX[te])[:,1]); print(f"  {nm} treino<{cut.date()} -> teste >=: AUC {pa:.3f} (n_teste={te.sum()})")
# placebo: embaralhar y
ys=pd.Series(rng.permutation(y.values)); print(f"  PLACEBO (y embaralhado) logistica: {auc_cv(lr,X,ys):.3f}  <- referencia do 'ruido puro'")
print("\n== (b) Interacoes: chi2 de celulas (n>=20) e Bonferroni")
c["agent_x_product"]=c.sales_agent+"|"+c["product"]
pairs=[("sales_agent","product"),("sector","product"),("sales_agent","sector"),("manager","product"),("regional_office","product"),("rev_bin","product"),("regional_office","sector"),("manager","sector")]
res=[]
for A,B in pairs:
    k=c[A].astype(str)+"|"+c[B].astype(str); vc=k.value_counts(); keep=k.isin(vc[vc>=20].index)
    ct=pd.crosstab(k[keep],c.won[keep]); chi,pv,dof,_=chi2_contingency(ct); res.append((f"{A} x {B}",keep.sum(),len(ct),pv))
for nm,n,cells,pv in res: print(f"  {nm:30s} n={n:5d} celulas={cells:4d} p={pv:.4f}  Bonferroni(8 testes)={'SIGNIF' if pv<0.05/8 else 'ruido'}")
print("\n== (c) Estabilidade: correlacao da win rate entre 1a e 2a metade do tempo (habilidade real se repete)")
mid=c.engage_date.median(); c["half"]=np.where(c.engage_date<=mid,"H1","H2"); print("  corte (mediana engage):",mid.date())
def stab(col,minn):
    g=c.groupby([col,"half"]).won.agg(["mean","size"]).unstack("half"); g=g[(g[("size","H1")]>=minn)&(g[("size","H2")]>=minn)]
    r,pv=pearsonr(g[("mean","H1")],g[("mean","H2")]); rs,ps=spearmanr(g[("mean","H1")],g[("mean","H2")]); print(f"  {col:16s} unidades={len(g):3d}  Pearson r={r:+.2f} (p={pv:.3f})  Spearman={rs:+.2f} (p={ps:.3f})")
stab("sales_agent",20); stab("account",20); stab("product",20); stab("sector",20); stab("manager",20)
print("  (r~0 => ranking de H1 nao prevê H2 => diferenca observada e ruido)")
# simulacao do que r seria sob zero habilidade, para o agente
sims=[]
for _ in range(500):
    y2=rng.permutation(c.won.values); tmp=c.assign(won=y2); g=tmp.groupby(["sales_agent","half"]).won.agg(["mean","size"]).unstack("half"); g=g[(g[("size","H1")]>=20)&(g[("size","H2")]>=20)]
    sims.append(pearsonr(g[("mean","H1")],g[("mean","H2")])[0])
print(f"  Referencia agente sob zero habilidade (500 permutacoes): r medio={np.mean(sims):+.2f}, p95={np.percentile(sims,95):+.2f}")
print("\n== (d) Desconto: close_value (Won) vs preco de tabela")
w=c[c.won==1]; r=w.close_value/w.sales_price; print(r.describe().round(3)); print("  %% Won com valor != preco:", round((r.sub(1).abs()>0.001).mean()*100,1))
print(w.groupby("product").apply(lambda g:(g.close_value/g.sales_price).mean()).round(3))
