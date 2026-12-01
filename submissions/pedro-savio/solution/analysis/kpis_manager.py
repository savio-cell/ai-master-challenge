"""Números dos KPIs de manager (empresa inteira). Uso: python3 -I analysis/kpis_manager.py <data_dir>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from leadscorer.data import load_tables
from leadscorer.curve import AgeCurve
from leadscorer import kpis_manager as K

t = load_tables(sys.argv[1]); c = AgeCurve.fit(t.pipeline); d = K.build(t, c)
r = d["regioes"]
print("== Receita por região (Won, mar–dez/2017) | total US$", f"{r['total']:,.0f}")
for x in r["regioes"]: print(f"  {x['regional_office']}: US$ {x['receita']:,.0f} ({x['share']:.1%}) | {x['ganhos']} ganhos | {x['vendedores']} vendedores | US$ {x['receita_por_vendedor']:,.0f}/vendedor | ticket US$ {x['ticket_medio']:,.0f}")
v_all = d["vendedores"]
sem = [x for x in v_all if x["conversao"]["pct"] is None]
print("\n== Vendedores sem nenhum deal na coorte oficial (conversão e tempo não calculáveis):", [(x["sales_agent"], x["regional_office"], f"US$ {x['receita']:,.0f} de receita") for x in sem])
v = [x for x in v_all if x["conversao"]["pct"] is not None]
print("\n== Vendedores com coorte: conversão ponta a ponta na coorte oficial | tempo médio | receita")
print("  Conversão: min", f"{min(x['conversao']['pct'] for x in v):.1%}", "max", f"{max(x['conversao']['pct'] for x in v):.1%}", "| IC95% exclui a empresa em", sum(x['conversao']['sinal'] is not None for x in v), "de", len(v))
print("  Tempo médio: min", min(x['ciclo']['media_dias'] for x in v if x['ciclo']['media_dias'] is not None), "max", max(x['ciclo']['media_dias'] for x in v if x['ciclo']['media_dias'] is not None), "| IC95% exclui a empresa em", sum(x['ciclo']['sinal'] is not None for x in v), "de", len(v))
rec = sorted(v_all, key=lambda x: -x["receita"]); print("  Receita: maior", rec[0]["sales_agent"], f"US$ {rec[0]['receita']:,.0f}", "| menor", rec[-1]["sales_agent"], f"US$ {rec[-1]['receita']:,.0f}")
from collections import Counter
print("  Produto líder em valor por vendedor:", dict(Counter(x["produto_valor"]["product"] for x in v if x["produto_valor"])))
print("  Produto líder em volume por vendedor:", dict(Counter(x["produto_volume"]["product"] for x in v if x["produto_volume"])))
s = d["setores"]
print("\n== Setor por receita:", [(x["sector"], f"{x['share']:.1%}", x["contas"]) for x in s["receita"][:4]])
print("== Setor que mais compra cada produto (top 1, % do produto, lift vs geral):")
for p in s["por_produto"]: t1 = p["top"][0]; print(f"  {p['product']} ({p['ganhos']} ganhos): {t1['sector']} {t1['share']:.1%} (geral {t1['share_geral']:.1%}, lift {t1['lift']})")
print("\n== Localização por receita:", [(x["location"], f"{x['share']:.1%}", x["contas"]) for x in d["localizacoes"][:4]])
