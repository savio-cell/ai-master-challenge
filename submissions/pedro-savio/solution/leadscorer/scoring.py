"""Score de deal = valor esperado (preço × chance de ganhar na idade atual), em percentil.

Por que não há perfil de cliente no score: setor, país, porte, idade da empresa,
conta e vendedor não separam deals que ganham dos que perdem (AUC 0,52 em validação
temporal; ver docs/ e process-log/). O que separa deals é valor (preço de tabela) e
idade no pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from .curve import AgeCurve
from .data import Tables, normalize_product


class ScoreError(ValueError):
    """Entrada inválida para pontuação (mensagem pensada para quem chama a API)."""


@dataclass(frozen=True)
class ScoringConfig:
    tier_a_min: float = 70.0
    tier_b_min: float = 35.0
    risk_p_close: float = 0.50  # abaixo disso o deal "em risco": metade já não fecha
    dead_p_close: float = 0.10  # abaixo disso o deal "provavelmente morto"
    # Chance de um Prospecting virar Engaging. Sem histórico no dataset: 1.0 = suposição neutra.
    prospect_conversion: float = 1.0


def _as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, pd.Timestamp):
        return value.date()
    return value


def _usd(v: float) -> str:
    return f"US$ {v:,.0f}".replace(",", ".")


QUADRANTES = {
    "prioridade_maxima": "Prioridade máxima",   # valor alto, chance alta
    "vale_resgatar": "Vale resgatar",           # valor alto, chance baixa
    "fechar_rapido": "Fechar rápido",           # valor baixo, chance alta
    "baixa_prioridade": "Baixa prioridade",     # valor baixo, chance baixa
}


def quadrante(value_rank: float, chance_rank: float, corte: float = 50.0) -> str:
    """Leitura em duas frentes (A18): valor em jogo (produto) x chance de fechamento (idade). Corte = mediana de cada eixo."""
    alto_valor, alta_chance = value_rank >= corte, chance_rank >= corte
    if alto_valor and alta_chance:
        return "prioridade_maxima"
    if alto_valor:
        return "vale_resgatar"
    return "fechar_rapido" if alta_chance else "baixa_prioridade"


class LeadScorer:
    def __init__(self, curve: AgeCurve, prices: dict[str, float], reference: tuple[np.ndarray, np.ndarray],
                 config: ScoringConfig | None = None, product_share: dict[str, float] | None = None):
        self.curve = curve
        self.product_share = product_share or {k: 1 / len(prices) for k in prices}
        self._age_weight = curve.n_open / curve.n_open.sum()
        won_by_product = {}
        if curve.won_products is not None:
            names, counts = np.unique(curve.won_products, return_counts=True)
            won_by_product = dict(zip(names.tolist(), counts.tolist()))
        self.won_by_product = won_by_product
        self.prices = prices
        self._canon = {k.lower(): k for k in prices}
        values, weights = (np.asarray(x, dtype=float) for x in reference)
        order = np.argsort(values, kind="stable")
        self._ref_values = values[order]
        self._ref_cum = np.cumsum(weights[order]) / weights.sum()
        self.cfg = config or ScoringConfig()
        self.risk_day = curve.first_age_below(self.cfg.risk_p_close)
        self.dead_day = curve.first_age_below(self.cfg.dead_p_close)

    @classmethod
    def from_tables(cls, tables: Tables, config: ScoringConfig | None = None,
                    cohort_end: str = "2017-06-30") -> "LeadScorer":
        curve = AgeCurve.fit(tables.pipeline, cohort_end=cohort_end)
        prices = tables.prices
        engaged = tables.pipeline[tables.pipeline["deal_stage"] != "Prospecting"]
        # Referência: valor esperado dos deals em andamento no histórico, em QUALQUER idade
        # (mix de produtos real × distribuição de idades dos deals abertos). Referenciar só a
        # entrada deixava o score em degraus: o envelhecimento só aparecia ao cruzar outro produto.
        share = engaged["product"].value_counts(normalize=True)
        age_weight = curve.n_open / curve.n_open.sum()
        values = np.concatenate([prices[prod] * curve.p_win for prod in share.index])
        weights = np.concatenate([sh * age_weight for sh in share.to_numpy()])
        return cls(curve, prices, (values, weights), config, product_share=share.to_dict())

    # ------------------------------------------------------------------ núcleo
    def _percentile(self, ev: float) -> float:
        """Percentil (rank médio) do valor esperado entre os deals em andamento do histórico."""
        if ev <= 0:
            return 0.0
        cum = self._ref_cum
        lo, hi = np.searchsorted(self._ref_values, ev, side="left"), np.searchsorted(self._ref_values, ev, side="right")
        below = cum[lo - 1] if lo > 0 else 0.0
        upto = cum[hi - 1] if hi > 0 else 0.0
        return float(100.0 * (below + upto) / 2)

    def _value_rank(self, price: float) -> float:
        """% do mix de deals (por produto) com preço abaixo do deste (empate conta metade)."""
        below = sum(sh for k, sh in self.product_share.items() if self.prices[k] < price)
        tie = sum(sh for k, sh in self.product_share.items() if self.prices[k] == price)
        return float(100 * (below + tie / 2))

    def _chance_rank(self, p_win: float) -> float:
        """% dos deals em andamento do histórico (pela distribuição de idades) com chance de ganhar menor que esta."""
        pw, w = self.curve.p_win, self._age_weight
        return float(100 * (w[pw < p_win].sum() + 0.5 * w[pw == p_win].sum()))

    def _previsao(self, age: int | None, as_of: date) -> dict | None:
        if age is None:
            return None
        o = self.curve.outlook(age)
        if o is None:
            return None
        o["fechar_entre"] = [str(as_of + timedelta(days=o["dias_p25"])), str(as_of + timedelta(days=o["dias_p75"]))]
        return o

    def _status(self, age: int) -> str:
        if age > self.curve.cohort["history_max_cycle_days"]:
            return "fora_do_historico"
        if age >= self.dead_day:
            return "provavelmente_morto"
        if age >= self.risk_day:
            return "em_risco"
        return "saudavel"

    def status_for_age(self, age: int) -> str:
        return self._status(age)

    def score(self, product: str, deal_stage: str, as_of, engage_date=None, prospect_date=None,
              sales_agent: str | None = None, account: str | None = None) -> dict:
        prod = self._canon.get(normalize_product(product).lower())
        if prod is None:
            raise ScoreError(f"Produto desconhecido: {product!r}. Válidos: {sorted(self.prices)}")
        stage = deal_stage.strip().capitalize()
        if stage in ("Won", "Lost"):
            raise ScoreError("Deal já encerrado (Won/Lost): não há o que priorizar.")
        if stage not in ("Prospecting", "Engaging"):
            raise ScoreError(f"deal_stage inválido: {deal_stage!r}. Use Prospecting ou Engaging.")
        as_of = _as_date(as_of)
        engage_date, prospect_date = _as_date(engage_date), _as_date(prospect_date)
        warnings: list[str] = []
        price = self.prices[prod]

        if stage == "Engaging":
            if engage_date is None:
                raise ScoreError("engage_date é obrigatório para deals em Engaging.")
            age = (as_of - engage_date).days
            if age < 0:
                raise ScoreError("engage_date é posterior à data de referência (as_of).")
            p_close, p_win = self.curve.at(age)
            status = self._status(age)
        else:
            age = None
            if prospect_date is not None:
                age = (as_of - prospect_date).days
                if age < 0:
                    raise ScoreError("prospect_date é posterior à data de referência (as_of).")
            p_close, p_win = self.curve.at(0)
            p_close *= self.cfg.prospect_conversion
            p_win *= self.cfg.prospect_conversion
            status = "prospecting"
            warnings.append(
                "Prospecting: o dataset não registra quantos viram Engaging nem em quanto tempo; "
                f"assumida conversão de {self.cfg.prospect_conversion:.0%} (parâmetro prospect_conversion)."
            )
            if age is None:
                warnings.append("Sem prospect_date: o tempo parado em Prospecting não pôde ser acompanhado.")
            else:
                warnings.append("O tempo em Prospecting não reduz o score (não há dados para calibrar esse decaimento).")
        if account is None:
            warnings.append("Deal sem conta: não altera o score (conta não prediz resultado), mas vale preencher.")

        n_won = self.won_by_product.get(prod, 0)
        if self.won_by_product and n_won < 30:
            warnings.append(
                f"{prod}: só {n_won} ganhos na coorte de calibração. O valor do produto é real, mas a chance de ganhar "
                "usa a curva geral (o produto não mostrou efeito) e deve ser lida com cautela.")

        ev = price * p_win
        pct = self._percentile(ev)
        tier = "A" if pct >= self.cfg.tier_a_min else "B" if pct >= self.cfg.tier_b_min else "C"
        if status in ("provavelmente_morto", "fora_do_historico"):
            tier = "C"

        result = {
            "score": round(pct, 1),
            "tier": tier,
            "status": status,
            "product": prod,
            "deal_stage": stage,
            "age_days": age,
            "price": price,
            "p_win": round(p_win, 4),
            "p_close": round(p_close, 4),
            "expected_value": round(ev, 2),
            "risk_from_day": self.risk_day,
            "dead_from_day": self.dead_day,
            "warnings": warnings,
            "value_rank": round(self._value_rank(price), 1),
            "chance_rank": round(self._chance_rank(p_win), 1),
            "confianca": "baixa" if (self.won_by_product and n_won < 30) else "normal",
            "quadrante": quadrante(self._value_rank(price), self._chance_rank(p_win)) if stage == "Engaging" else None,
            "previsao": self._previsao(age if stage == "Engaging" else None, as_of),
        }
        result["factors"] = self._factors(result)
        result["next_action"] = self._next_action(result)
        result["explanation"] = self._explain(result)
        return result

    # ------------------------------------------------------------ explicação
    def _factors(self, r: dict) -> list[dict]:
        c = self.curve.cohort
        f = [{
            "fator": "Valor do produto",
            "detalhe": f"{r['product']} custa {_usd(r['price'])} de tabela (o valor fechado histórico fica próximo do preço de tabela).",
            "efeito": "define o teto do valor esperado",
        }]
        if r["deal_stage"] == "Engaging":
            lose = max(r["p_close"] - r["p_win"], 0)
            f.append({
                "fator": "Tempo no pipeline",
                "detalhe": (f"{r['age_days']} dias em Engaging. Entre deals da mesma idade, historicamente "
                            f"{r['p_win']:.0%} ganham, {lose:.0%} perdem e {1 - r['p_close']:.0%} nunca fecham."),
                "efeito": "reduz o valor esperado conforme o deal envelhece",
            })
            f.append({
                "fator": "Ponto de atenção",
                "detalhe": (f"Em risco a partir de {r['risk_from_day']} dias (metade já não fecha); "
                            f"provavelmente morto a partir de {r['dead_from_day']}. "
                            f"Nenhum deal fechou depois de {c['history_max_cycle_days']} dias."),
                "efeito": r["status"],
            })
        w = self.curve.won_cycles
        fast, slow = w[w <= 20], w[w > 20]
        f.append({
            "fator": "Referência de tempo de venda",
            "detalhe": (f"Deals ganhos têm dois ritmos: {len(fast) / len(w):.0%} fecham em até 20 dias (média de "
                        f"{fast.mean():.0f}) e {len(slow) / len(w):.0%} levam em média {slow.mean():.0f} dias "
                        f"(até {c['history_max_cycle_days']}). Não há um tempo médio único."),
            "efeito": "contexto, não entra na conta",
        })
        return f

    @staticmethod
    def _next_action(r: dict) -> str:
        s = r["status"]
        if s == "prospecting":
            return "Qualificar e mover para Engaging; registre a data de entrada para acompanhar o tempo."
        if s in ("provavelmente_morto", "fora_do_historico"):
            return "Contato direto agora para reativar ou encerrar o deal; a chance histórica de ganhar é inferior a 6%."
        if s == "em_risco":
            return "Priorizar contato esta semana: a chance de fechar está caindo rápido."
        return "Seguir a cadência normal; ainda dentro do ciclo típico de venda."

    @staticmethod
    def _explain(r: dict) -> str:
        quem = (f"{r['product']}, {r['age_days']} dias em Engaging" if r["deal_stage"] == "Engaging" else f"{r['product']}, em Prospecting")
        parts = [f"{quem}. Prioridade {r['score']:.0f} (tier {r['tier']}): valor esperado de {_usd(r['expected_value'])} "
                 f"({_usd(r['price'])} × {r['p_win']:.0%} de chance), acima de {min(r['score'], 99):.0f}% dos deals em andamento no histórico."]
        vr, cr = r["value_rank"], r["chance_rank"]
        if r["deal_stage"] == "Engaging":
            if vr - cr >= 40:
                parts.append(f"A nota vem do VALOR, não da chance: o preço está acima de {min(vr, 99):.0f}% do mix de produtos, "
                             f"mas a chance de ganhar nessa idade ({r['age_days']} dias) está acima de só {cr:.0f}% dos deals.")
            elif cr - vr >= 40:
                parts.append(f"A nota vem da CHANCE: está acima de {min(cr, 99):.0f}% dos deals em probabilidade, "
                             f"mas o preço está acima de só {vr:.0f}% do mix.")
            else:
                parts.append(f"Valor (acima de {min(vr, 99):.0f}% do mix) e chance (acima de {min(cr, 99):.0f}%) contribuem de forma parecida.")
        else:
            parts.append(f"{r['product']} em Prospecting; a chance de ganhar assume a de um deal recém-entrado em Engaging.")
        pv = r.get("previsao")
        if pv:
            parts.append(f"Se for ganho, o fechamento costuma levar de {pv['dias_p25']} a {pv['dias_p75']} dias a partir de hoje.")
        parts.append(r["next_action"])
        return " ".join(parts)


def rank_open_deals(tables: Tables, scorer: LeadScorer, as_of) -> pd.DataFrame:
    """Pontua todos os deals abertos (Engaging + Prospecting) do pipeline e ordena por prioridade."""
    p = tables.pipeline
    open_ = p[p["deal_stage"].isin(["Engaging", "Prospecting"])].merge(tables.teams, on="sales_agent", how="left")
    as_of_d = _as_date(as_of)
    rows = []
    for r in open_.itertuples():
        if r.deal_stage == "Engaging" and r.engage_date.date() > as_of_d:
            continue  # em as_of o deal ainda não tinha entrado em Engaging
        res = scorer.score(
            product=r.product, deal_stage=r.deal_stage, as_of=as_of,
            engage_date=None if pd.isna(r.engage_date) else r.engage_date,
            sales_agent=r.sales_agent, account=None if pd.isna(r.account) else r.account,
        )
        rows.append({
            "opportunity_id": r.opportunity_id, "sales_agent": r.sales_agent, "manager": r.manager,
            "regional_office": r.regional_office, "account": None if pd.isna(r.account) else r.account,
            "engage_date": None if pd.isna(r.engage_date) else str(r.engage_date.date()),
            **{k: res[k] for k in ("product", "deal_stage", "age_days", "status", "p_win", "p_close", "price", "expected_value",
                                   "score", "tier", "value_rank", "chance_rank", "quadrante", "confianca", "next_action")},
            "fechar_min_dias": res["previsao"]["dias_p25"] if res["previsao"] else None,
            "fechar_max_dias": res["previsao"]["dias_p75"] if res["previsao"] else None,
        })
    return pd.DataFrame(rows).sort_values(["score", "expected_value"], ascending=False).reset_index(drop=True)
