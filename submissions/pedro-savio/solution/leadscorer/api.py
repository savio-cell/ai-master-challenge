"""API HTTP + painel do Lead Scorer.

Rodar (dentro de solution/):  uvicorn leadscorer.api:app --reload
Painel: http://127.0.0.1:8000     Documentação da API: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .data import load_tables
from . import kpis_manager
from .insights import agentes_do_escopo, build_summary, tempo_ate_ganhar, tempo_por_produto
from .scoring import LeadScorer, ScoreError, rank_open_deals

DATA_DIR = Path(os.environ.get("LEADSCORER_DATA", Path(__file__).resolve().parents[1] / "data"))
STATIC_DIR = Path(__file__).resolve().parent / "static"
# Data de referência dos deals do dataset (último dia com dados). Em /score o padrão é "hoje".
DATASET_AS_OF = date(2017, 12, 31)


class DealIn(BaseModel):
    product: str = Field(..., examples=["GTX Pro"])
    deal_stage: Literal["Prospecting", "Engaging"]
    engage_date: Optional[date] = Field(None, description="Obrigatório em Engaging: dia em que entrou em Engaging.")
    prospect_date: Optional[date] = Field(None, description="Opcional em Prospecting: dia em que o lead entrou.")
    as_of: Optional[date] = Field(None, description="Data de referência. Padrão: hoje.")
    sales_agent: Optional[str] = None
    account: Optional[str] = None


def create_app(data_dir: Path | str = DATA_DIR) -> FastAPI:
    tables = load_tables(data_dir)
    scorer = LeadScorer.from_tables(tables)
    tempo = tempo_ate_ganhar(scorer.curve)  # bootstrap uma vez só
    tempo_prod = tempo_por_produto(scorer.curve)
    app = FastAPI(title="Lead Scorer", version="0.3.0",
                  description="Score de prioridade de deals com explicação, calibrado no histórico do CRM.")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return Response(status_code=204)

    @app.get("/health")
    def health():
        return {"status": "ok", "deals_no_historico": int(len(tables.pipeline))}

    @app.get("/filters")
    def filters():
        teams = tables.teams.sort_values(["regional_office", "manager", "sales_agent"])
        return {
            "vendedores": teams.to_dict(orient="records"),
            "managers": sorted(teams["manager"].unique()),
            "regioes": sorted(teams["regional_office"].unique()),
            "produtos": [{"product": k, "preco_tabela": v} for k, v in sorted(tables.prices.items(), key=lambda kv: -kv[1])],
        }

    @app.get("/curve")
    def curve():
        c = scorer.curve
        pontos = [0, 14, 30, 60, 75, 90, 105, 120, c.max_age]
        return {
            "coorte": c.cohort,
            "em_risco_a_partir_de_dias": scorer.risk_day,
            "provavelmente_morto_a_partir_de_dias": scorer.dead_day,
            "por_idade": [{"idade_dias": a, "p_fechar": round(float(c.p_close[a]), 4),
                           "p_ganhar": round(float(c.p_win[a]), 4), "deals_abertos": int(c.n_open[a])} for a in pontos],
            "serie": [{"idade_dias": a, "p_fechar": round(float(c.p_close[a]), 4), "p_ganhar": round(float(c.p_win[a]), 4),
                      "deals_abertos": int(c.n_open[a])}
                      for a in range(c.max_age + 1)],
        }

    @app.get("/summary")
    def summary(as_of: date = Query(DATASET_AS_OF, description="Data de referência (padrão: último dia do dataset)."),
                sales_agent: Optional[str] = Query(None, description="Restringe os produtos que mais vendem a um vendedor."),
                manager: Optional[str] = Query(None, description="Restringe os produtos que mais vendem à equipe de um manager.")):
        # Calibração (curva, tempo até ganhar) é sempre do histórico inteiro: por vendedor a amostra seria pequena demais.
        return build_summary(tables, scorer, as_of, tempo=tempo, tempo_produto=tempo_prod, sales_agent=sales_agent, manager=manager)

    @app.get("/manager-kpis")
    def manager_kpis(sales_agent: Optional[str] = Query(None), manager: Optional[str] = Query(None)):
        """KPIs de equipe: por vendedor, região, setor e localização. Sem parâmetros: empresa inteira."""
        agents = agentes_do_escopo(tables, sales_agent, manager)
        return kpis_manager.build(tables, scorer.curve, agents)

    @app.post("/score")
    def score(deal: DealIn):
        try:
            res = scorer.score(
                product=deal.product, deal_stage=deal.deal_stage, as_of=deal.as_of or date.today(),
                engage_date=deal.engage_date, prospect_date=deal.prospect_date,
                sales_agent=deal.sales_agent, account=deal.account)
        except ScoreError as e:
            raise HTTPException(status_code=422, detail=str(e))
        res["as_of_usado"] = str(deal.as_of or date.today())
        return res

    @app.get("/pipeline")
    def pipeline(
        as_of: date = Query(DATASET_AS_OF, description="Data de referência (padrão: último dia do dataset)."),
        sales_agent: Optional[str] = None, manager: Optional[str] = None, regional_office: Optional[str] = None,
        tier: Optional[Literal["A", "B", "C"]] = None,
        deal_stage: Optional[Literal["Prospecting", "Engaging"]] = Query(None, description="Filtra por stage. Prospecting depende de uma suposição de conversão."),
        top: int = Query(50, ge=1, le=5000),
    ):
        df = rank_open_deals(tables, scorer, as_of)
        for col, val in (("sales_agent", sales_agent), ("manager", manager), ("regional_office", regional_office),
                         ("tier", tier), ("deal_stage", deal_stage)):
            if val is not None:
                df = df[df[col] == val]
        total = len(df)
        return {"as_of": str(as_of), "total_filtrado": total, "retornados": min(top, total),
                "deals": json.loads(df.head(top).to_json(orient="records"))}

    return app


app = create_app()
