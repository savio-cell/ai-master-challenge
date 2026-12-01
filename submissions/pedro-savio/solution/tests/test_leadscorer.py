from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from leadscorer import LeadScorer, ScoreError, load_tables, rank_open_deals
from leadscorer.api import create_app

DATA = Path(__file__).resolve().parents[1] / "data"
AS_OF = date(2017, 12, 31)


@pytest.fixture(scope="module")
def tables():
    return load_tables(DATA)


@pytest.fixture(scope="module")
def scorer(tables):
    return LeadScorer.from_tables(tables)


def engaged_days_ago(n):
    return AS_OF - timedelta(days=n)


# ---------------------------------------------------------------- dados
def test_gtxpro_alias_normalizado(tables):
    assert "GTXPro" not in set(tables.pipeline["product"])
    assert tables.pipeline["product"].isin(tables.products["product"]).all()


# ---------------------------------------------------------------- curva
def test_curva_nao_crescente_e_em_0_1(scorer):
    c = scorer.curve
    assert np.all(np.diff(c.p_close) <= 1e-12) and np.all(np.diff(c.p_win) <= 1e-12)
    assert (c.p_close >= 0).all() and (c.p_close <= 1).all()
    assert (c.p_win <= c.p_close + 1e-12).all()


def test_curva_zero_alem_do_maximo_historico(scorer):
    assert scorer.curve.at(scorer.curve.max_age + 1) == (0.0, 0.0)
    assert scorer.curve.at(scorer.curve.max_age)[0] == 0.0


def test_curva_caracterizacao_numeros_do_levantamento(scorer):
    # Faixas amplas ancoradas no levantamento (docs/levantamento_numeros.txt), não em ajuste fino.
    assert 0.30 <= scorer.curve.at(90)[1] <= 0.42
    assert 80 <= scorer.risk_day <= 100
    assert 110 <= scorer.dead_day <= 125
    assert 0.12 <= scorer.curve.cohort["never_closed_pct"] <= 0.20


# ---------------------------------------------------------------- score
def test_mais_velho_pontua_menos(scorer):
    novo = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(20))
    velho = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(100))
    assert novo["score"] > velho["score"] and novo["expected_value"] > velho["expected_value"]


def test_score_decai_continuamente_com_a_idade_no_mesmo_produto(scorer):
    # Regressão do E12: com a referência só na entrada, idades de 10 a 64 dias davam o mesmo score (88,4).
    scores = [scorer.score("GTX Plus Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(d))["score"] for d in (10, 30, 50, 70, 85)]
    assert all(a > b for a, b in zip(scores, scores[1:])), scores


def test_produto_mais_caro_pontua_mais_na_mesma_idade(scorer):
    caro = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(30))
    barato = scorer.score("MG Special", "Engaging", AS_OF, engage_date=engaged_days_ago(30))
    assert caro["score"] > barato["score"]


def test_deal_alem_do_historico_vira_tier_c_e_score_zero(scorer):
    r = scorer.score("GTK 500", "Engaging", AS_OF, engage_date=engaged_days_ago(200))
    assert r["score"] == 0 and r["tier"] == "C" and r["status"] == "fora_do_historico"
    assert "reativar ou encerrar" in r["next_action"]


def test_status_em_risco_e_morto(scorer):
    em_risco = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(scorer.risk_day))
    morto = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(scorer.dead_day))
    assert em_risco["status"] == "em_risco" and morto["status"] == "provavelmente_morto" and morto["tier"] == "C"


def test_explicacao_contem_produto_idade_e_fatores(scorer):
    r = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(35))
    assert "GTX Pro" in r["explanation"] and "35 dias" in r["explanation"]
    assert {f["fator"] for f in r["factors"]} >= {"Valor do produto", "Tempo no pipeline", "Referência de tempo de venda"}


def test_alias_e_caixa_do_produto(scorer):
    a = scorer.score("GTXPro", "Engaging", AS_OF, engage_date=engaged_days_ago(10))
    b = scorer.score("gtx pro", "Engaging", AS_OF, engage_date=engaged_days_ago(10))
    assert a["product"] == b["product"] == "GTX Pro" and a["score"] == b["score"]


def test_prospecting_sem_data_funciona_e_avisa(scorer):
    r = scorer.score("GTX Pro", "Prospecting", AS_OF)
    assert r["status"] == "prospecting" and r["age_days"] is None
    assert any("prospect_date" in w for w in r["warnings"]) and any("conversão" in w for w in r["warnings"])


def test_conta_e_vendedor_nao_alteram_o_score(scorer):
    base = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(40))
    comum = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(40), account="Kan-code", sales_agent="Darcel Schlecht")
    assert base["score"] == comum["score"]


@pytest.mark.parametrize("kwargs,msg", [
    (dict(product="Foo", deal_stage="Engaging", engage_date=engaged_days_ago(5)), "Produto desconhecido"),
    (dict(product="GTX Pro", deal_stage="Won", engage_date=engaged_days_ago(5)), "encerrado"),
    (dict(product="GTX Pro", deal_stage="Engaging"), "engage_date é obrigatório"),
    (dict(product="GTX Pro", deal_stage="Engaging", engage_date=AS_OF + timedelta(days=1)), "posterior"),
    (dict(product="GTX Pro", deal_stage="Negotiating"), "inválido"),
])
def test_entradas_invalidas(scorer, kwargs, msg):
    with pytest.raises(ScoreError, match=msg):
        scorer.score(as_of=AS_OF, **kwargs)


# ---------------------------------------------------------------- ranking
def test_ranking_cobre_todos_os_abertos_sem_nulos(tables, scorer):
    df = rank_open_deals(tables, scorer, AS_OF)
    esperado = int(tables.pipeline["deal_stage"].isin(["Engaging", "Prospecting"]).sum())
    assert len(df) == esperado
    assert df["score"].notna().all() and df["score"].between(0, 100).all()
    assert df["score"].is_monotonic_decreasing


def test_ranking_deals_fora_do_historico_ficam_no_fim(tables, scorer):
    df = rank_open_deals(tables, scorer, AS_OF)
    mortos = df[df["status"] == "fora_do_historico"]
    assert len(mortos) > 0 and (mortos["score"] == 0).all()


# ---------------------------------------------------------------- API
@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(DATA))


def test_api_score_ok(client):
    r = client.post("/score", json={"product": "GTX Pro", "deal_stage": "Engaging", "engage_date": "2017-12-01", "as_of": "2017-12-31"})
    assert r.status_code == 200
    body = r.json()
    assert body["age_days"] == 30 and body["tier"] in {"A", "B", "C"} and body["explanation"]


def test_api_score_erro_422_com_mensagem(client):
    r = client.post("/score", json={"product": "GTX Pro", "deal_stage": "Engaging", "as_of": "2017-12-31"})
    assert r.status_code == 422 and "engage_date" in r.text


def test_api_pipeline_filtra_por_vendedor_e_tier(client):
    r = client.get("/pipeline", params={"sales_agent": "Darcel Schlecht", "top": 5})
    body = r.json()
    assert r.status_code == 200 and body["retornados"] <= 5
    assert all(d["sales_agent"] == "Darcel Schlecht" for d in body["deals"])
    r2 = client.get("/pipeline", params={"tier": "A", "top": 3}).json()
    assert all(d["tier"] == "A" for d in r2["deals"])


def test_mensagem_usa_maximo_do_historico_inteiro_nao_o_da_coorte(tables, scorer):
    cl = tables.pipeline[tables.pipeline["deal_stage"].isin(["Won", "Lost"])]
    maximo = int((cl["close_date"] - cl["engage_date"]).dt.days.max())
    assert scorer.curve.cohort["history_max_cycle_days"] == maximo
    r = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(60))
    assert any(f"depois de {maximo} dias" in f["detalhe"] for f in r["factors"])


def test_api_pipeline_filtra_por_stage(client):
    body = client.get("/pipeline", params={"deal_stage": "Engaging", "top": 50}).json()
    assert body["deals"] and all(d["deal_stage"] == "Engaging" for d in body["deals"])


def test_api_curve(client):
    body = client.get("/curve").json()
    assert body["em_risco_a_partir_de_dias"] < body["provavelmente_morto_a_partir_de_dias"]


# ---------------------------------------------------------------- painel / insights (E13: métricas com ficha)
def test_painel_servido_na_raiz(client):
    r = client.get("/")
    assert r.status_code == 200 and "Lead Scorer" in r.text and "text/html" in r.headers["content-type"]


def test_summary_tempo_em_dois_grupos_sem_mediana(client):
    t = client.get("/summary").json()["tempo_ate_ganhar"]
    assert abs(t["rapido"]["pct"] + t["lento"]["pct"] - 1) < 1e-3
    assert t["rapido"]["media_dias"] < 20 < t["lento"]["media_dias"]
    assert t["media_ic95_dias"][0] < t["media_geral_dias"] < t["media_ic95_dias"][1]
    assert sum(b["won"] for b in t["histograma"]) == t["n"]
    assert "mediana" not in str(client.get("/summary").json()).lower()
    assert "median" not in str(client.get("/curve").json()).lower()


def test_summary_receita_por_produto_fecha_com_o_dataset(client, tables):
    prods = client.get("/summary").json()["produtos"]
    total = tables.pipeline.loc[tables.pipeline["deal_stage"] == "Won", "close_value"].sum()
    assert abs(sum(p["receita"] for p in prods) - total) < 1
    assert prods[0]["product"] == "GTX Pro"


def test_summary_saude_do_pipeline_fecha_com_os_abertos(client, tables):
    pipe = client.get("/summary", params={"as_of": "2017-12-31"}).json()["pipeline"]
    engaging = int((tables.pipeline["deal_stage"] == "Engaging").sum())
    assert sum(pipe[k]["deals"] for k in ("saudavel", "em_risco", "provavelmente_morto", "fora_do_historico")) == engaging
    assert pipe["prospecting"]["deals"] == 500


def test_chance_de_ganhar_tres_desfechos_somam_um(client):
    c = client.get("/summary").json()["chance_de_ganhar"]
    assert abs(c["ganham_pct"] + c["perdem_pct"] + c["nunca_fecham_pct"] - 1) < 2e-3


def test_pipeline_em_data_anterior_ignora_deals_que_ainda_nao_existiam(client, tables):
    cedo = client.get("/pipeline", params={"as_of": "2017-06-30", "top": 5000, "deal_stage": "Engaging"}).json()
    esperado = int(((tables.pipeline["deal_stage"] == "Engaging") & (tables.pipeline["engage_date"] <= "2017-06-30")).sum())
    assert cedo["total_filtrado"] == esperado and all(d["age_days"] >= 0 for d in cedo["deals"])


def test_filters_lista_todos_os_vendedores_do_cadastro(client, tables):
    f = client.get("/filters").json()
    assert len(f["vendedores"]) == len(tables.teams) and len(f["produtos"]) == 7


# ---------------------------------------------------------------- v0.3: decomposição, previsão, produto
def test_score_alto_por_valor_e_explicado(scorer):
    """GTK 500 aos 95 dias: score 100 vem do preço, não da chance. A explicação tem que dizer isso."""
    r = scorer.score("GTK 500", "Engaging", AS_OF, engage_date=engaged_days_ago(95))
    assert r["score"] >= 99 and r["value_rank"] > 95 and r["chance_rank"] < 30
    assert "VALOR" in r["explanation"] and "100%" not in r["explanation"]
    assert r["confianca"] == "baixa" and any("ganhos na coorte" in w for w in r["warnings"])


def test_previsao_de_fechamento_e_coerente(scorer):
    o = scorer.curve.outlook(30)
    assert o["dias_p25"] <= o["dias_p75"] and 0 <= o["chance_30d"] <= 1
    assert scorer.curve.outlook(500) is None  # além do histórico: sem previsão
    r = scorer.score("GTX Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(30))
    a, b = r["previsao"]["fechar_entre"]
    assert a <= b and r["previsao"]["n_base"] >= 30


def test_produto_nao_muda_o_tempo_de_venda(scorer):
    from leadscorer.insights import tempo_por_produto
    x = tempo_por_produto(scorer.curve, n_perm=500)
    assert x["teste"]["produto_muda_o_tempo"] is False  # E o painel precisa dizer isso, não inventar diferença
    assert any(p["amostra_pequena"] for p in x["produtos"])
    assert x["teste"]["amplitude_observada_dias"] < x["teste"]["amplitude_acaso_p95_dias"]


def test_summary_traz_tempo_por_produto(client):
    d = client.get("/summary").json()
    assert "tempo_por_produto" in d and len(d["tempo_por_produto"]["produtos"]) == 7
    row = client.get("/pipeline?top=1").json()["deals"][0]
    assert {"value_rank", "chance_rank", "fechar_min_dias", "confianca"} <= set(row)


def test_summary_por_vendedor_e_manager_soma_igual_ao_total(client, tables):
    total = sum(p["receita"] for p in client.get("/summary").json()["produtos"])
    teams = tables.teams
    por_mgr = sum(sum(p["receita"] for p in client.get("/summary", params={"manager": m}).json()["produtos"]) for m in teams["manager"].unique())
    por_agente = sum(sum(p["receita"] for p in client.get("/summary", params={"sales_agent": a}).json()["produtos"]) for a in teams["sales_agent"])
    assert abs(por_mgr - total) < 1 and abs(por_agente - total) < 1


def test_summary_escopo_vazio_nao_quebra(client):
    d = client.get("/summary", params={"sales_agent": "Fulano Inexistente"}).json()
    assert d["produtos"] == [] and d["produto_lider_receita"] is None
    mgr = client.get("/filters").json()["managers"][0]
    equipe = {v["sales_agent"] for v in client.get("/filters").json()["vendedores"] if v["manager"] == mgr}
    rows = client.get("/pipeline", params={"manager": mgr, "top": 5000}).json()["deals"]
    assert rows and {r["sales_agent"] for r in rows} <= equipe


def test_kpis_escopados_usam_a_mesma_coorte(client, tables):
    """Soma dos vendedores = empresa (mesma população) e escopo vazio não quebra."""
    emp = client.get("/summary").json()
    assert emp["empresa"] is None and emp["chance_de_ganhar"]["engajados"] == 3180
    nomes = tables.teams["sales_agent"].tolist()
    soma = sum(client.get("/summary", params={"sales_agent": a}).json()["chance_de_ganhar"]["engajados"] for a in nomes)
    assert soma == 3180
    mgr = client.get("/summary", params={"manager": tables.teams["manager"].iloc[0]}).json()
    assert mgr["empresa"]["chance_de_ganhar"]["engajados"] == 3180 and mgr["chance_de_ganhar"]["engajados"] < 3180
    vazio = client.get("/summary", params={"sales_agent": "Ninguém"}).json()
    assert vazio["chance_de_ganhar"]["engajados"] == 0 and vazio["tempo_ate_ganhar"]["n"] == 0


def test_central_sem_travados_gera_aviso(client, tables):
    central = tables.teams[tables.teams["regional_office"] == "Central"]["manager"].iloc[0]
    d = client.get("/summary", params={"manager": central}).json()["chance_de_ganhar"]
    assert d["nunca_fecham_pct"] == 0 and d["aviso"] and abs(d["win_rate_entre_fechados"] - 0.63) < 0.05


def test_intervalo_de_confianca_contem_a_estimativa(client):
    d = client.get("/summary", params={"sales_agent": "Rosalina Dieter"}).json()
    lo, hi = d["chance_de_ganhar"]["ganham_ic95"]
    assert lo <= d["chance_de_ganhar"]["ganham_pct"] <= hi


# ---------------------------------------------------------------- KPIs de manager
def test_kpis_manager_somam_com_o_total(client):
    emp = client.get("/manager-kpis").json()
    total = sum(r["receita"] for r in emp["regioes"]["regioes"])
    assert abs(total - emp["regioes"]["total"]) < 1
    assert abs(sum(v["receita"] for v in emp["vendedores"]) - total) < 1
    assert abs(sum(x["receita"] for x in emp["setores"]["receita"]) - total) < 1
    assert abs(sum(x["receita"] for x in emp["localizacoes"]) - total) < 1
    assert sum(v["conversao"]["deals"] for v in emp["vendedores"]) == 3180  # mesma coorte do resto do painel


def test_kpis_manager_escopo_e_sinal(client, tables):
    mgr = tables.teams["manager"].iloc[0]
    d = client.get("/manager-kpis", params={"manager": mgr}).json()
    equipe = set(tables.teams[tables.teams["manager"] == mgr]["sales_agent"])
    assert {v["sales_agent"] for v in d["vendedores"]} == equipe
    assert len(d["regioes"]["regioes"]) == 3  # região sempre comparativa
    for v in d["vendedores"]:
        lo, hi = v["conversao"]["ic95"]
        assert lo <= v["conversao"]["pct"] <= hi
        if v["conversao"]["sinal"] == "acima":
            assert lo > 0.53 - 0.01
    for p in d["setores"]["por_produto"]:
        assert 0 < p["top"][0]["share"] <= 1


def test_quadrante_duas_frentes(scorer):
    from leadscorer.scoring import quadrante
    assert quadrante(80, 80) == "prioridade_maxima"
    assert quadrante(80, 20) == "vale_resgatar"
    assert quadrante(20, 80) == "fechar_rapido"
    assert quadrante(20, 20) == "baixa_prioridade"
    r = scorer.score("GTX Plus Pro", "Engaging", AS_OF, engage_date=engaged_days_ago(10))
    assert r["quadrante"] == "prioridade_maxima"
    p = scorer.score("GTX Plus Pro", "Prospecting", AS_OF)
    assert p["quadrante"] is None
