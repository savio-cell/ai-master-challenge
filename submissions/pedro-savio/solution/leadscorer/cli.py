"""Linha de comando: ranking de prioridades para a segunda-feira.

    python -m leadscorer.cli --as-of 2017-12-31 --agent "Darcel Schlecht" --top 15
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .data import load_tables
from .scoring import LeadScorer, rank_open_deals


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(Path(__file__).resolve().parents[1] / "data"))
    ap.add_argument("--as-of", default="2017-12-31", help="Data de referência (AAAA-MM-DD).")
    ap.add_argument("--agent"), ap.add_argument("--manager"), ap.add_argument("--region")
    ap.add_argument("--stage", choices=["Prospecting", "Engaging"], help="Filtra por stage.")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args(argv)

    tables = load_tables(a.data)
    scorer = LeadScorer.from_tables(tables)
    df = rank_open_deals(tables, scorer, pd.Timestamp(a.as_of).date())
    for col, val in (("sales_agent", a.agent), ("manager", a.manager), ("regional_office", a.region), ("deal_stage", a.stage)):
        if val:
            df = df[df[col] == val]
    print(f"Em risco a partir de {scorer.risk_day} dias | provavelmente morto a partir de {scorer.dead_day} dias")
    print(df.groupby(["tier", "status"]).size().rename("deals").to_string(), "\n")
    cols = ["opportunity_id", "sales_agent", "product", "deal_stage", "age_days", "p_win", "expected_value", "score", "tier", "status"]
    print(df[cols].head(a.top).to_string(index=False))


if __name__ == "__main__":
    main()
