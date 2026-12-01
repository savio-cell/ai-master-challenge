"""Curva de idade: chance de um deal em Engaging ainda fechar/ganhar, por dias abertos.

Reconstrução (os dados não têm histórico de stage): cada deal é tratado como
"em Engaging" de engage_date até close_date. Para uma idade `a`, os deals abertos
naquele dia são os que fecham depois de `a` mais os que nunca fecham.

    p_close(a) = fecham depois de a / abertos em a
    p_win(a)   = ganham depois de a  / abertos em a

Só entra a coorte completa: engage_date a partir do primeiro close_date do dataset
(antes disso só aparecem deals de ciclo longo, o que infla o win rate) e até
`cohort_end` (com pelo menos ~180 dias de observação e antes do pico anômalo de
deals abertos de julho/2017).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class AgeCurve:
    p_close: np.ndarray  # índice = idade em dias
    p_win: np.ndarray
    n_open: np.ndarray
    won_cycles: np.ndarray  # ciclos (dias) dos Won da coorte
    cohort: dict  # metadados da coorte usada (para auditoria e explicação)
    won_products: np.ndarray | None = None  # produto de cada Won da coorte, alinhado a won_cycles
    cohort_deals: pd.DataFrame | None = None  # coorte inteira (sales_agent, product, deal_stage, cycle): uma população só

    @property
    def max_age(self) -> int:
        return len(self.p_close) - 1

    def at(self, age: int) -> tuple[float, float]:
        """(p_close, p_win) para um deal aberto há `age` dias. Zero além do máximo histórico."""
        if age < 0:
            raise ValueError("idade negativa")
        if age > self.max_age:
            return 0.0, 0.0
        return float(self.p_close[age]), float(self.p_win[age])

    def outlook(self, age: int, horizon: int = 30, fast_limit: int = 20, min_n: int = 30) -> dict | None:
        """Quando um deal aberto há `age` dias fecha, SE for ganho: ciclos dos Won da coorte maiores que `age`.

        Devolve a faixa típica (25%–75%) dos dias que faltam e a chance de ganhar dentro de `horizon` dias,
        condicionada a ganhar. Não é uma previsão pontual: a faixa existe porque os ciclos são bimodais.
        """
        w = self.won_cycles
        rem = w[w > age] - age
        if len(rem) < min_n:
            return None
        out = {
            "n_base": int(len(rem)),
            "dias_p25": int(round(float(np.percentile(rem, 25)))),
            "dias_p75": int(round(float(np.percentile(rem, 75)))),
            f"chance_{horizon}d": round(float((rem <= horizon).mean()), 3),
        }
        if age < fast_limit:
            out["rapido_pct"] = round(float((w[w > age] <= fast_limit).mean()), 3)
        return out

    def first_age_below(self, threshold: float) -> int:
        """Primeira idade em que p_close cai abaixo de `threshold`."""
        idx = np.where(self.p_close < threshold)[0]
        return int(idx[0]) if len(idx) else self.max_age + 1

    @classmethod
    def fit(cls, pipeline: pd.DataFrame, cohort_end: str = "2017-06-30") -> "AgeCurve":
        closed = pipeline[pipeline["deal_stage"].isin(["Won", "Lost"])]
        cohort_start = closed["close_date"].min()
        end = pd.Timestamp(cohort_end)
        co = pipeline[
            (pipeline["deal_stage"] != "Prospecting")
            & (pipeline["engage_date"] >= cohort_start)
            & (pipeline["engage_date"] <= end)
        ]
        cl = co[co["deal_stage"].isin(["Won", "Lost"])].copy()
        cl["cycle"] = (cl["close_date"] - cl["engage_date"]).dt.days
        stuck = int((co["deal_stage"] == "Engaging").sum())
        max_cycle = int(cl["cycle"].max())
        cycles = cl["cycle"].to_numpy()
        won = (cl["deal_stage"] == "Won").to_numpy()

        ages = np.arange(max_cycle + 1)
        later = np.array([(cycles > a).sum() for a in ages])
        later_won = np.array([((cycles > a) & won).sum() for a in ages])
        n_open = stuck + later
        # Enforça não-crescente: o ruído amostral não pode fazer a chance subir com a idade.
        p_close = np.minimum.accumulate(later / n_open)
        p_win = np.minimum.accumulate(later_won / n_open)

        won_cycles = cycles[won]
        meta = {
            "cohort_engage_from": str(cohort_start.date()),
            "cohort_engage_to": str(end.date()),
            "deals": int(len(co)),
            "won": int(won.sum()),
            "lost": int((~won).sum()),
            "never_closed": stuck,
            "never_closed_pct": round(stuck / len(co), 4),
            "max_cycle_days": max_cycle,
            # Máximo no histórico inteiro (a coorte pode ter um máximo menor): é este que vai nas mensagens.
            "history_max_cycle_days": int((closed["close_date"] - closed["engage_date"]).dt.days.max()),
            "win_cycle_mean": round(float(won_cycles.mean()), 1),
            "win_share_within_20d": round(float((won_cycles <= 20).mean()), 3),
            "win_share_over_60d": round(float((won_cycles > 60).mean()), 3),
        }
        return cls(p_close=p_close, p_win=p_win, n_open=n_open, won_cycles=won_cycles.astype(int), cohort=meta,
                   won_products=cl.loc[won, "product"].to_numpy(),
                   cohort_deals=co.assign(cycle=(co["close_date"] - co["engage_date"]).dt.days)[["sales_agent", "product", "deal_stage", "cycle"]].reset_index(drop=True))
