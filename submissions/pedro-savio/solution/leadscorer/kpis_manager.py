"""KPIs de manager. Definições em docs/definicoes-de-metricas.md (seção D).

Dois cuidados que valem para todos:
  * Receita, produto e setor usam os deals Won do dataset inteiro (close_date existe de mar a dez/2017, sem truncamento).
  * Conversão e tempo de venda usam só a coorte oficial (mesma população do resto do painel, ver E3/E13).
"""
from __future__ import annotations

import pandas as pd

from .curve import AgeCurve
from .data import Tables
from .insights import chance_de_ganhar, tempo_ate_ganhar


def _won(tables: Tables, agents: list[str] | None = None) -> pd.DataFrame:
    w = (tables.pipeline[tables.pipeline["deal_stage"] == "Won"]
         .merge(tables.accounts[["account", "sector", "office_location"]], on="account", how="left")
         .merge(tables.teams[["sales_agent", "manager", "regional_office"]], on="sales_agent", how="left"))
    return w if not agents else w[w["sales_agent"].isin(agents)]


def _share(part: float, total: float) -> float:
    return round(float(part / total), 4) if total else 0.0


def _sinal(ic: list[float] | None, ref: float | None) -> str | None:
    """Só marca diferença quando o intervalo de confiança inteiro está de um lado da referência."""
    if not ic or ref is None:
        return None
    return "acima" if ic[0] > ref else "abaixo" if ic[1] < ref else None


def vendedores(tables: Tables, curve: AgeCurve, agents: list[str] | None = None, n_boot: int = 500) -> list[dict]:
    won = _won(tables)
    emp_c, emp_t = chance_de_ganhar(curve), tempo_ate_ganhar(curve, n_boot=n_boot)
    team = tables.teams.set_index("sales_agent")
    rows = []
    for a in sorted(agents or team.index.tolist()):
        ch, tp = chance_de_ganhar(curve, [a]), tempo_ate_ganhar(curve, n_boot=n_boot, agents=[a])
        w = won[won["sales_agent"] == a]
        rec = float(w["close_value"].sum())
        pv = w.groupby("product")["close_value"].sum().sort_values(ascending=False)
        pq = w.groupby("product").size().sort_values(ascending=False)
        rows.append({
            "sales_agent": a, "manager": team.loc[a, "manager"] if a in team.index else None,
            "regional_office": team.loc[a, "regional_office"] if a in team.index else None,
            "conversao": {"deals": ch["engajados"], "ganhos": ch["n_ganhos"], "pct": ch["ganham_pct"], "ic95": ch["ganham_ic95"],
                          "entre_fechados": ch["win_rate_entre_fechados"], "nunca_fecham_pct": ch["nunca_fecham_pct"],
                          "sinal": _sinal(ch["ganham_ic95"], emp_c["ganham_pct"])},
            "ciclo": {"n": tp["n"], "media_dias": tp["media_geral_dias"], "ic95": tp["media_ic95_dias"],
                      "pct_rapido": tp["rapido"]["pct"] if tp["rapido"] else None, "amostra_pequena": tp["amostra_pequena"],
                      "sinal": _sinal(tp["media_ic95_dias"], emp_t["media_geral_dias"])},
            "sem_deals": bool(ch["engajados"] == 0 and len(w) == 0),
            "receita": round(rec, 2), "ganhos": int(len(w)), "ticket_medio": round(rec / len(w), 2) if len(w) else None,
            "produto_valor": ({"product": pv.index[0], "receita": round(float(pv.iloc[0]), 2), "share": _share(pv.iloc[0], rec)} if len(pv) else None),
            "produto_volume": ({"product": pq.index[0], "ganhos": int(pq.iloc[0]), "share": _share(pq.iloc[0], len(w))} if len(pq) else None),
        })
    return rows


def regioes(tables: Tables) -> dict:
    """Receita por região (sempre as três, para comparar) e por mês de fechamento."""
    w = _won(tables)
    total = float(w["close_value"].sum())
    ativos = tables.pipeline["sales_agent"].unique()  # 5 vendedores existem no cadastro mas não têm nenhum deal
    nvend = tables.teams[tables.teams["sales_agent"].isin(ativos)].groupby("regional_office").size()
    out = []
    for reg, g in w.groupby("regional_office"):
        rec = float(g["close_value"].sum())
        out.append({"regional_office": reg, "receita": round(rec, 2), "share": _share(rec, total), "ganhos": int(len(g)),
                    "vendedores": int(nvend.get(reg, 0)), "receita_por_vendedor": round(rec / max(int(nvend.get(reg, 0)), 1), 2),
                    "ticket_medio": round(rec / len(g), 2)})
    m = w.assign(mes=w["close_date"].dt.to_period("M").astype(str)).groupby(["mes", "regional_office"])["close_value"].sum().unstack(fill_value=0)
    return {"regioes": sorted(out, key=lambda r: -r["receita"]), "total": round(total, 2),
            "mensal": [{"mes": i, **{c: round(float(v), 2) for c, v in r.items()}} for i, r in m.iterrows()]}


def setores(tables: Tables, agents: list[str] | None = None) -> dict:
    w = _won(tables, agents)
    total = float(w["close_value"].sum())
    by = w.groupby("sector").agg(receita=("close_value", "sum"), ganhos=("close_value", "size"), contas=("account", "nunique")).sort_values("receita", ascending=False)
    receita = [{"sector": i, "receita": round(float(r.receita), 2), "share": _share(r.receita, total), "ganhos": int(r.ganhos), "contas": int(r.contas)} for i, r in by.iterrows()]
    geral = w.groupby("sector").size() / max(len(w), 1)
    por_prod = []
    for prod, g in w.groupby("product"):
        cnt = g.groupby("sector").size().sort_values(ascending=False)
        top = [{"sector": s, "ganhos": int(n), "share": _share(n, len(g)), "share_geral": round(float(geral.get(s, 0)), 4),
                "lift": round(float(n / len(g) / geral.get(s, 1)), 2) if geral.get(s, 0) else None} for s, n in cnt.head(3).items()]
        por_prod.append({"product": prod, "ganhos": int(len(g)), "top": top})
    return {"total": round(total, 2), "receita": receita, "por_produto": sorted(por_prod, key=lambda x: -x["ganhos"])}


def localizacoes(tables: Tables, agents: list[str] | None = None) -> list[dict]:
    w = _won(tables, agents)
    total = float(w["close_value"].sum())
    by = w.groupby("office_location").agg(receita=("close_value", "sum"), ganhos=("close_value", "size"), contas=("account", "nunique")).sort_values("receita", ascending=False)
    return [{"location": i, "receita": round(float(r.receita), 2), "share": _share(r.receita, total), "ganhos": int(r.ganhos), "contas": int(r.contas)} for i, r in by.iterrows()]


def build(tables: Tables, curve: AgeCurve, agents: list[str] | None = None) -> dict:
    return {"vendedores": vendedores(tables, curve, agents), "regioes": regioes(tables),
            "setores": setores(tables, agents), "localizacoes": localizacoes(tables, agents)}
