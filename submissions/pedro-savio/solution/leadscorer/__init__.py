"""Lead Scorer: prioriza deals do CRM por valor esperado e idade no pipeline."""
from .curve import AgeCurve
from .data import Tables, load_tables
from .scoring import LeadScorer, ScoreError, ScoringConfig, rank_open_deals

__all__ = ["AgeCurve", "Tables", "load_tables", "LeadScorer", "ScoreError", "ScoringConfig", "rank_open_deals"]
