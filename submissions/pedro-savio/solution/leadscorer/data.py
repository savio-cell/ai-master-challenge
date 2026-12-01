"""Carga e normalização das tabelas do CRM."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

# O pipeline grafa "GTXPro"; o catálogo grafa "GTX Pro". Sem isso o join perde 1.147 deals.
PRODUCT_ALIASES = {"GTXPro": "GTX Pro"}
SECTOR_ALIASES = {"technolgy": "technology"}


def normalize_product(name: str) -> str:
    name = name.strip()
    return PRODUCT_ALIASES.get(name, name)


@dataclass(frozen=True)
class Tables:
    pipeline: pd.DataFrame
    products: pd.DataFrame
    teams: pd.DataFrame
    accounts: pd.DataFrame

    @property
    def prices(self) -> dict[str, float]:
        return dict(zip(self.products["product"], self.products["sales_price"].astype(float)))


def load_tables(data_dir: str | Path) -> Tables:
    d = Path(data_dir)
    pipeline = pd.read_csv(d / "sales_pipeline.csv", parse_dates=["engage_date", "close_date"])
    products = pd.read_csv(d / "products.csv")
    teams = pd.read_csv(d / "sales_teams.csv")
    accounts = pd.read_csv(d / "accounts.csv")
    pipeline["product"] = pipeline["product"].replace(PRODUCT_ALIASES)
    accounts["sector"] = accounts["sector"].replace(SECTOR_ALIASES)
    unknown = set(pipeline["product"]) - set(products["product"])
    if unknown:
        raise ValueError(f"Produtos do pipeline fora do catálogo: {sorted(unknown)}")
    return Tables(pipeline=pipeline, products=products, teams=teams, accounts=accounts)
