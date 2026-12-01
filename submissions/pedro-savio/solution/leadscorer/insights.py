"""Números do painel. Definições em docs/definicoes-de-metricas.md (população, estatística, janela)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .curve import AgeCurve
from .data import Tables
from .scoring import LeadScorer, _as_date

FAST_LIMIT_DAYS = 20


def _cohort(curve: AgeCurve, agents: list[str] | None) -> pd.DataFrame:
    d = curve.cohort_deals
    return d if not agents else d[d["sales_agent"].isin(agents)]


def _wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    ph = k / n
    den = 1 + z * z / n
    ctr = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [round(float(ctr - h), 4), round(float(ctr + h), 4)]


def tempo_ate_ganhar(curve: AgeCurve, fast_limit: int = FAST_LIMIT_DAYS, n_boot: int = 2000, seed: int = 0,
                     agents: list[str] | None = None) -> dict:
    """Ciclo dos Won da coorte oficial, em DOIS grupos. A média geral é só referência e a
    mediana não é usada: com dois grupos ela cai numa zona rala e oscila (E13)."""
    d = _cohort(curve, agents)
    w = d.loc[d["deal_stage"] == "Won", "cycle"].to_numpy(dtype=float)
    if len(w) == 0:
        return {"n": 0, "limite_rapido_dias": fast_limit, "amostra_pequena": True, "rapido": None, "lento": None,
                "media_geral_dias": None, "media_ic95_dias": None, "histograma": []}
    fast, slow = w[w <= fast_limit], w[w > fast_limit]
    boot = np.random.default_rng(seed).choice(w, size=(n_boot, len(w)), replace=True).mean(axis=1)
    hist = [{"de": a + 1, "ate": a + 10, "won": int(((w > a) & (w <= a + 10)).sum())}
            for a in range(0, int(w.max()), 10)]
    return {
        "n": int(len(w)),
        "amostra_pequena": bool(len(w) < 30),
        "limite_rapido_dias": fast_limit,
        "rapido": {"pct": round(len(fast) / len(w), 4), "media_dias": round(float(fast.mean()), 1) if len(fast) else None},
        "lento": {"pct": round(len(slow) / len(w), 4), "media_dias": round(float(slow.mean()), 1) if len(slow) else None,
                  "p10_dias": int(round(float(np.percentile(slow, 10)))) if len(slow) else None,
                  "p90_dias": int(round(float(np.percentile(slow, 90)))) if len(slow) else None},
        "media_geral_dias": round(float(w.mean()), 1),
        "media_ic95_dias": [round(float(np.percentile(boot, 2.5)), 1), round(float(np.percentile(boot, 97.5)), 1)],
        "histograma": hist,
    }


def tempo_por_produto(curve: AgeCurve, min_n: int = 30, n_boot: int = 1000, n_perm: int = 2000, seed: int = 0) -> dict:
    """Ciclo dos Won da coorte oficial por produto + teste de permutação: o produto muda o tempo de venda?

    Teste: amplitude (maior média − menor média) entre produtos com >= min_n ganhos, comparada à amplitude
    que o acaso produz ao embaralhar os ciclos entre produtos. Sem scipy, para o painel rodar só com numpy.
    """
    w = curve.won_cycles.astype(float)
    prod = np.asarray(curve.won_products)
    rng = np.random.default_rng(seed)
    rows = []
    for name in sorted(set(prod)):
        x = w[prod == name]
        boot = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(axis=1)
        rows.append({"product": name, "n_won": int(len(x)), "media_dias": round(float(x.mean()), 1),
                     "media_ic95_dias": [round(float(np.percentile(boot, 2.5)), 1), round(float(np.percentile(boot, 97.5)), 1)],
                     "pct_rapido": round(float((x <= FAST_LIMIT_DAYS).mean()), 3), "amostra_pequena": bool(len(x) < min_n)})
    names = [r["product"] for r in rows if not r["amostra_pequena"]]
    mask = np.isin(prod, names)
    idx = {n: i for i, n in enumerate(names)}
    codes = np.array([idx[n] for n in prod[mask]])
    x = w[mask]
    counts = np.bincount(codes)
    means = np.bincount(codes, weights=x) / counts
    obs = float(means.max() - means.min())
    spreads = np.empty(n_perm)
    for i in range(n_perm):
        m = np.bincount(codes, weights=rng.permutation(x)) / counts
        spreads[i] = m.max() - m.min()
    p_perm = float((1 + (spreads >= obs).sum()) / (n_perm + 1))
    return {
        "produtos": rows,
        "teste": {"produtos_no_teste": names, "min_n": min_n, "amplitude_observada_dias": round(obs, 1),
                  "amplitude_acaso_p95_dias": round(float(np.percentile(spreads, 95)), 1),
                  "p_permutacao": round(p_perm, 3), "produto_muda_o_tempo": bool(p_perm < 0.05),
                  "media_geral_dias": round(float(w.mean()), 1)},
    }


def chance_de_ganhar(curve: AgeCurve, agents: list[str] | None = None) -> dict:
    """Won, Lost e nunca fecham, cada um sobre todos os engajados da coorte oficial (do escopo, se pedido)."""
    d = _cohort(curve, agents)
    n = len(d)
    won, lost = int((d["deal_stage"] == "Won").sum()), int((d["deal_stage"] == "Lost").sum())
    stuck = n - won - lost
    out = {"engajados": n, "amostra_pequena": bool(n < 60), "n_ganhos": won, "n_perdidos": lost, "n_nunca_fecham": stuck,
           "ganham_pct": round(won / n, 4) if n else None, "perdem_pct": round(lost / n, 4) if n else None,
           "nunca_fecham_pct": round(stuck / n, 4) if n else None,
           "ganham_ic95": _wilson(won, n), "aviso": None,
           "win_rate_entre_fechados": round(won / (won + lost), 4) if won + lost else None,
           "entre_fechados_ic95": _wilson(won, won + lost)}
    if agents and n >= 30 and stuck == 0:
        out["aviso"] = ("Nenhum deal deste escopo ficou aberto na coorte (mar–jun); os abertos dele entraram depois. "
                        "O ponta a ponta fica acima da empresa por construção: compare o 'entre fechados'.")
    return out


def produtos(tables: Tables, sales_agent: str | None = None, manager: str | None = None) -> list[dict]:
    """Receita e volume de Won por produto; opcionalmente só de um vendedor ou de um manager (equipe)."""
    won = tables.pipeline[tables.pipeline["deal_stage"] == "Won"]
    if sales_agent:
        won = won[won["sales_agent"] == sales_agent]
    if manager:
        team = tables.teams.loc[tables.teams["manager"] == manager, "sales_agent"]
        won = won[won["sales_agent"].isin(team)]
    if won.empty:
        return []
    g = won.groupby("product").agg(won=("close_value", "size"), receita=("close_value", "sum"), ticket=("close_value", "mean"))
    g["pct_receita"] = g["receita"] / g["receita"].sum()
    g["preco_tabela"] = g.index.map(tables.prices)
    g = g.sort_values("receita", ascending=False)
    return [{"product": i, "won": int(r.won), "receita": round(float(r.receita), 2), "ticket": round(float(r.ticket), 2),
             "pct_receita": round(float(r.pct_receita), 4), "preco_tabela": float(r.preco_tabela)} for i, r in g.iterrows()]


def saude_pipeline(tables: Tables, scorer: LeadScorer, as_of) -> dict:
    as_of = _as_date(as_of)
    p = tables.pipeline
    eng = p[(p["deal_stage"] == "Engaging") & (p["engage_date"].dt.date <= as_of)]
    ages = (pd.Timestamp(as_of) - eng["engage_date"]).dt.days
    status = ages.map(scorer.status_for_age)
    price = eng["product"].map(tables.prices)
    out = {}
    for s in ("saudavel", "em_risco", "provavelmente_morto", "fora_do_historico"):
        m = status == s
        out[s] = {"deals": int(m.sum()), "valor_tabela": round(float(price[m].sum()), 2)}
    pro = p[p["deal_stage"] == "Prospecting"]
    out["prospecting"] = {"deals": int(len(pro)), "valor_tabela": round(float(pro["product"].map(tables.prices).sum()), 2)}
    return out


def agentes_do_escopo(tables: Tables, sales_agent: str | None, manager: str | None) -> list[str] | None:
    if sales_agent:
        return [sales_agent]
    if manager:
        return tables.teams.loc[tables.teams["manager"] == manager, "sales_agent"].tolist()
    return None


def build_summary(tables: Tables, scorer: LeadScorer, as_of, tempo: dict | None = None,
                  tempo_produto: dict | None = None, sales_agent: str | None = None, manager: str | None = None) -> dict:
    c = scorer.curve
    prods = produtos(tables, sales_agent, manager)
    agents = agentes_do_escopo(tables, sales_agent, manager)
    t_empresa = tempo or tempo_ate_ganhar(c)
    return {
        "as_of": str(_as_date(as_of)),
        "coorte": c.cohort,
        "limiares": {"em_risco_dias": scorer.risk_day, "morto_dias": scorer.dead_day,
                     "historico_max_dias": c.cohort["history_max_cycle_days"]},
        "tempo_ate_ganhar": tempo_ate_ganhar(c, n_boot=1000, agents=agents) if agents else t_empresa,
        "empresa": ({"tempo_ate_ganhar": t_empresa, "chance_de_ganhar": chance_de_ganhar(c)} if agents else None),
        "tempo_por_produto": tempo_produto or tempo_por_produto(c),
        "chance_de_ganhar": chance_de_ganhar(c, agents),
        "produtos": prods,
        "escopo": {"sales_agent": sales_agent, "manager": manager},
        "produto_lider_receita": prods[0]["product"] if prods else None,
        "produto_lider_volume": max(prods, key=lambda x: x["won"])["product"] if prods else None,
        "pipeline": saude_pipeline(tables, scorer, as_of),
    }
