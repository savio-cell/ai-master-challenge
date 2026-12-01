# Registro de métricas (fonte única)

Toda métrica citada no projeto, no painel ou nas conversas está aqui, com **uma única**
forma de calcular, a função do código que a calcula e a população usada. Se uma métrica
muda, a mudança é declarada aqui primeiro ("mudou de X para Y, porque ...").
Um teste (`tests/test_definicoes.py`) quebra se uma função citada aqui deixar de existir.

## Objetivo do desafio (build-003 Lead Scorer)

Uma ferramenta que o vendedor abre na segunda-feira, vê o pipeline e sabe onde focar,
com dados reais, lógica de score e **explicação do porquê**. As quatro perguntas do
usuário: (1) qual lead priorizar e por quê; (2) qual vendedor recebe os melhores leads;
(3) tempo médio de fechamento; (4) produto que mais vende.

## O que os dados são (e não são)

- 8.800 oportunidades: 4.238 Won, 2.473 Lost, 1.589 Engaging, 500 Prospecting.
- `close_date` só existe de 01/03/2017 a 31/12/2017. Deals que entraram antes de março
  só aparecem se tiveram ciclo longo (seleção à esquerda). Por isso as estatísticas de
  tempo e de win rate saem só da **coorte oficial**.
- **Coorte oficial:** deals com `engage_date` de 01/03/2017 a 30/06/2017 (3.180 deals:
  1.686 Won, 991 Lost, 503 nunca fecharam). Fim em junho: seguimento de 184+ dias e
  antes do pico anômalo de abertos de julho/2017.
- Sem histórico de stage: cada deal é tratado como "em Engaging" de `engage_date` até
  `close_date`. Prospecting não tem data nem desfecho no dataset.
- Dados provavelmente sintéticos (fechamentos em fim de semana na mesma proporção dos
  dias úteis). A data de referência dos abertos (31/12/2017) é uma convenção.

## A. Métricas em uso no produto (painel, API, score)

| # | Métrica | Como é calculada (única forma) | População | Função | Valor atual |
|---|---|---|---|---|---|
| A1 | **Tempo até ganhar** | Dois grupos de `close_date − engage_date`: até 20 dias e acima de 20. Reporta % e média de cada grupo. Média geral só como referência, com IC95% por bootstrap (2.000 reamostragens). **Sem mediana** | Won da coorte oficial (1.686) | `leadscorer.insights.tempo_ate_ganhar` (aceita `agents`: mesmo cálculo restrito a vendedores/equipe, com `amostra_pequena` se < 30 ganhos) | 42,2% em ~8 dias; 57,8% em ~81 dias (p10–p90: 52–109); média geral 50,6 (IC 48,7–52,5) |
| A2 | **Chance de ganhar de ponta a ponta** | Won, Lost e nunca fecham, cada um ÷ todos os engajados | Engajados da coorte oficial (3.180) | `leadscorer.insights.chance_de_ganhar` (aceita `agents`; devolve IC95% de Wilson e `aviso` se o escopo não tem deals travados na coorte) | 53,0% ganham (IC 51–55%), 31,2% perdem, 15,8% nunca fecham |
| A3 | Win rate entre fechados | Won ÷ (Won + Lost). **Sempre rotulado "entre fechados"** | Won+Lost da coorte oficial | `leadscorer.insights.chance_de_ganhar` | 63,0% |
| A4 | **Curva de idade** | Para cada idade `a`: abertos em `a` = fecham depois de `a` + nunca fecham. P(fechar) = fecham depois ÷ abertos. P(ganhar) = ganham depois ÷ abertos. Forçada a não crescer | Coorte oficial | `leadscorer.curve.AgeCurve.fit` | P(ganhar): 53% no dia 0, 36% aos 90, 4% aos 120 |
| A5 | **Em risco a partir de** | Primeira idade em que P(fechar) < 50% | Curva A4 | `leadscorer.curve.AgeCurve.first_age_below` | 90 dias |
| A6 | **Provavelmente morto a partir de** | Primeira idade em que P(fechar) < 10% | Curva A4 | `leadscorer.curve.AgeCurve.first_age_below` | 117 dias |
| A7 | Máximo do histórico | Maior `close_date − engage_date` entre todos os fechados. Acima disso: "fora do histórico" | Dataset inteiro (Won+Lost) | `leadscorer.curve.AgeCurve.fit` | 138 dias |
| A8 | **Valor esperado do deal** | `sales_price` do produto × P(ganhar) na idade atual | Deal aberto | `leadscorer.scoring.LeadScorer.score` | ex.: GTX Pro aos 30 dias ≈ US$ 2.406 |
| A9 | **Score (0–100)** (89% determinado pelo preço do produto: ver `docs/score_decomposicao_numeros.txt`) | Percentil do valor esperado (rank médio, ponderado) entre os deals em andamento do histórico, em qualquer idade (mix de produtos × distribuição de idades). Valor esperado zero = score 0 | Deals engajados do dataset | `leadscorer.scoring.LeadScorer.score` | — |
| A10 | **Tier A/B/C** | A: score ≥ 70; B: score ≥ 35; C: abaixo. Deal provavelmente morto ou fora do histórico é sempre C. Limiares configuráveis | Score A9 | `leadscorer.scoring.ScoringConfig` | — |
| A11 | **Situação do deal** | saudável (< 90 d), em risco (90–116 d), provavelmente morto (117–138 d), fora do histórico (> 138 d); Prospecting à parte | Idade do deal vs A5, A6, A7 | `leadscorer.scoring.LeadScorer.status_for_age` | 110 / 86 / 102 / 1.291 deals em 31/12/2017 |
| A12 | **Produto que mais vende** | Receita (`close_value`) e volume (contagem de Won) por produto, lado a lado | Won do dataset inteiro | `leadscorer.insights.produtos` | Receita: GTX Pro (US$ 3,51 mi). Volume: GTX Basic (915) |
| A13 | **Saúde do pipeline aberto** | Contagem e valor de tabela de Engaging por situação A11, na data de referência. Deals que entram depois da data de referência ficam de fora | Engaging do dataset | `leadscorer.insights.saude_pipeline` | ver A11 |
| A14 | Ranking de deals abertos | Score A9 de cada Engaging e Prospecting, ordenado por score e valor esperado | Abertos do dataset | `leadscorer.scoring.rank_open_deals` | 2.089 deals |
| A15 | **Previsão de fechamento (se for ganho)** | Ciclos dos Won da coorte com ciclo > idade atual `a`; dias que faltam = ciclo − `a`. Reporta a faixa 25%–75% (não um ponto, por causa dos dois ritmos) e a % que fecha em até 30 dias. Sem previsão se houver menos de 30 deals na base | Won da coorte oficial, todos os produtos | `leadscorer.curve.AgeCurve.outlook` | deal de 30 dias: 34–62 dias; de 95 dias: 5–18 dias |
| A16 | **Tempo de venda por produto + veredito** | Média e IC95% (bootstrap) por produto; teste de permutação da amplitude (maior média − menor média) entre produtos com ≥ 30 ganhos. Veredito: o produto muda o tempo? | Won da coorte oficial | `leadscorer.insights.tempo_por_produto` | amplitude 4,4 d vs 9,8 d do acaso (p = 0,775): não muda. GTK 500 tem 9 ganhos: amostra pequena |
| A17 | **Decomposição da nota** | `value_rank` = % do mix de produtos com preço menor; `chance_rank` = % dos deals em andamento (pela distribuição de idades) com chance de ganhar menor. Explica de onde vem o score: valor ou chance | Mix de produtos e curva A4 | `leadscorer.scoring.LeadScorer.score` | GTK 500, 95 dias: valor 99,8; chance 12,9; score 100 |
| A18 | **Leitura em duas frentes (quadrante)** | Eixo 1 **Valor em jogo** = `value_rank` (A17; preço de tabela do produto). Eixo 2 **Chance de fechamento** = `chance_rank` (A17; chance de ganhar pela idade, igual para todos os produtos). Corte 50 em cada eixo (mediana): valor alto + chance alta = *Prioridade máxima*; valor alto + chance baixa = *Vale resgatar*; valor baixo + chance alta = *Fechar rápido*; valor baixo + chance baixa = *Baixa prioridade*. Prospecting fica sem quadrante (não tem idade). **Não substitui o score A9**: é uma segunda leitura exibida ao lado | Engaging | `leadscorer.scoring.quadrante` | — |

## B. Medições de análise (não entram no score; justificam o que ficou de fora)

| # | O que mede | Como mede | Resultado | Script |
|---|---|---|---|---|
| B1 | Atributos preveem ganho? | Regressão logística e gradient boosting, validação temporal (treina antes de 01/06/2017, testa depois), sem usar o ciclo (vazaria o futuro) | AUC 0,52 (placebo: 0,49): sem poder preditivo | `analysis/falsify.py` |
| B2 | Interações (vendedor×produto, setor×produto etc.) | Qui-quadrado das células com correção de Bonferroni | Nenhuma passa | `analysis/falsify.py` |
| B3 | Efeito do vendedor no win rate | Win rate ajustado pelo tamanho da amostra (bayes empírico) + estabilidade entre metades do tempo | ~1 ponto percentual de desvio real; ranking colapsa para 62,3%–63,8% | `analysis/agent_signal.py` |
| B4 | Vendedor trava deals? | % de deals que nunca fecham por vendedor, comparado entre duas coortes | Não é estável (r negativo). Exceção: 3 vendedores com 0% de travados, causa desconhecida | `analysis/stuck.py` |
| B5 | Faturamento da conta → produto | Cramér V do mix de produto por quartil de receita; só deals com conta | V = 0,065: real, mas pequeno (produto caro em 47,6% no quartil maior vs 40,8% no menor) | `analysis/affinity.py` |
| B6 | Conta tem produto preferido? | Acerto do produto mais comprado pela conta em H1 prevendo H2 | 20,6% vs 19,9% do acaso: inútil | `analysis/affinity.py` |
| B7 | Vendedor × produto em volume | Cramér V do mix + estabilidade do mix entre metades | V = 0,275; r = +0,93 (forte e estável): especialização de carteira | `analysis/affinity.py` |
| B8 | Vendedor × produto em resultado | Estabilidade do win rate de cada célula entre metades | r = +0,05 (acaso chega a +0,22): sem afinidade de resultado | `analysis/affinity.py` |
| B9 | `close_value` vs preço de tabela | Razão `close_value ÷ sales_price` nos Won | Média 0,996, desvio ~10%: o preço de tabela serve de valor esperado | `analysis/falsify.py` |
| B10 | Por que a "mediana" oscilava | Mesma pergunta em 5 populações + bootstrap | Mediana do ciclo Won: IC95% 51–61; média: 48,7–52,5 | `analysis/ciclo.py` |
| B11 | Artefato de seleção à esquerda | Win rate e ciclo de quem entrou antes de março vs coorte completa | 72,8% vs 60,8% de win rate: efeito falso de "trimestre" | `analysis/anomaly.py` |
| B12 | Pico de abertos em julho/2017 | % de deals ainda abertos por mês de entrada | 33,6% em jul vs ~14% nos outros meses. **Localizado (B15):** vem da região Central; a causa dentro da Central segue desconhecida | `analysis/age.py` |
| B14 | Quanta informação há por vendedor? | Deals e ganhos por vendedor na coorte oficial; meia-largura do IC95% (Wilson); r entre duas metades aleatórias | 30 vendedores, mediana de 102 deals e 53 ganhos; IC de ±6 a ±14 p.p. Em parte a variação é de região, não de vendedor | `analysis/amostra_vendedor.py` (saída em `docs/amostra_vendedor_numeros.txt`) |
| B15 | Região Central: abertos e taxa de ganho | Deals em Engaging por mês de entrada e região; win rate entre fechados e ponta a ponta por região; r entre metades dentro de cada região | Entre fechados: Central 62,6%, East 63,1%, West 63,3%. Ponta a ponta: Central 62,6%, East 50,2%, West 46,8%, só porque os 408 abertos da Central entraram em jul–ago e não estão na coorte. Dentro da região, r entre 0,06 e 0,16 (entre fechados) | `analysis/central.py` e `docs/central_numeros.txt` |
| B13 | O produto muda o tempo de venda? | Kruskal-Wallis (p = 0,83), qui-quadrado rápido/lento (p = 0,56), estabilidade entre metades (r = −0,02) e permutação da amplitude (A16) | Não muda. Mesma conclusão em quatro testes | `analysis/produto_tempo.py` (saída em `docs/produto_tempo_numeros.txt`) e `leadscorer.insights.tempo_por_produto` |

## C. Métricas descontinuadas (não usar)

| Métrica | Por quê |
|---|---|
| Mediana do ciclo de venda | Instável com dois grupos (E13) |
| "Win rate 63%" sem rótulo | Ignora os 15,8% que nunca fecham (E1) |
| P(Won \| ciclo > X) como chance de um deal aberto | Condiciona no futuro (E2) |
| Estatísticas de tempo com a coorte abr–jun ou com o dataset inteiro | Truncamento à esquerda ou população diferente (E3, E13) |
| Teste de setor, receita e funcionários da conta sobre "travar" | 68% dos abertos não têm conta, o teste descarta essas linhas (E5) |
| Score contra os deals na entrada | Dava degraus (E12) |

## D. KPIs de manager (aba "Equipe e KPIs")

Escopo: vendedor, equipe de um manager ou empresa. Receita, produto, setor e localização usam todos os deals **Won** do dataset (close_date de mar a dez/2017, sem truncamento). Conversão e tempo de venda usam só a **coorte oficial**. Diferença entre vendedores só recebe marca (▲▼) quando o IC95% inteiro fica de um lado da média da empresa.

| # | KPI | Definição (única) | Função | Observação |
|---|---|---|---|---|
| D1 | Tempo médio de venda por vendedor | Média de `close_date − engage_date` dos Won do vendedor na coorte, com IC95% (bootstrap) e % que fecha em até 20 dias. Sem mediana. Amostra pequena se < 30 ganhos | `leadscorer.kpis_manager.vendedores` (usa `leadscorer.insights.tempo_ate_ganhar`) | Só 2 de 30 vendedores têm IC fora da média da empresa: diferença compatível com o acaso |
| D2 | Produto que cada vendedor mais vende, em valor e em volume | Maior soma de `close_value` e maior contagem de Won por produto, por vendedor, com % do total dele | `leadscorer.kpis_manager.vendedores` | Valor e volume dão produtos diferentes (GTX Pro vs GTX Basic): mostrar os dois |
| D3 | Receita por vendedor | Soma de `close_value` dos Won do vendedor (mar–dez/2017), nº de ganhos e ticket médio | `leadscorer.kpis_manager.vendedores` | 5 vendedores do cadastro não têm nenhum deal (receita 0) |
| D4 | Faturamento por região | Soma de `close_value` dos Won por `regional_office`, por mês de fechamento; receita por vendedor ativo (com ≥ 1 deal) | `leadscorer.kpis_manager.regioes` | Sempre as três regiões, para comparar |
| D5 | Conversão por vendedor | Ganhos ÷ todos os deals engajados do vendedor na coorte (ganhos + perdidos + nunca fecham), com IC95% de Wilson. "Entre fechados" ao lado. Equivale a "10 deals, 1 fechou = 10%", mas só com deals de coorte completa (sem deals recentes ainda abertos) | `leadscorer.kpis_manager.vendedores` (usa `leadscorer.insights.chance_de_ganhar`) | A Central não tem deals travados na coorte (E17): compare "entre fechados" |
| D6 | Setor que mais compra cada produto | Por produto, setor da conta com mais Won, % das compras do produto, % do setor em todas as compras e lift (razão). Lift ≈ 1 = só é o maior setor | `leadscorer.kpis_manager.setores` | Retail lidera quase tudo com lift ≈ 1: sem afinidade setor × produto |
| D7 | Setor que mais traz receita | Soma de `close_value` dos Won por setor da conta, com % do total e nº de contas | `leadscorer.kpis_manager.setores` | Setor tem 4 a 17 contas: poucas |
| D8 | Localização do cliente que mais traz receita | Soma de `close_value` dos Won por `office_location` da conta | `leadscorer.kpis_manager.localizacoes` | 84% nos EUA (71 de 85 contas); fora dos EUA cada país é 1 conta |

## Regras de uso

1. Nunca citar mediana sem intervalo de confiança.
2. Em distribuição com dois grupos, reportar os grupos, não um centro.
3. Percentual sempre com denominador escrito e desfechos em três classes.
4. Estatística de tempo e de win rate só da coorte oficial.
5. Número no texto = número de uma saída de script salva em `docs/`.
6. **Uma métrica, uma função.** Se precisar de outra forma de calcular, entra uma nova linha aqui com outro nome, e a antiga vai para a seção C.

## Ritual antes de agir

1. **Objetivo:** qual das 4 perguntas isso responde, em uma frase.
2. **Dados:** o que eles são e não são (janela, seleção, nulos).
3. **Definição:** a métrica está neste registro? Se não, criar a linha antes de calcular.
4. **Hipótese:** o que espero ver e por quê.
5. Só então executar. Depois, comparar com a hipótese e registrar a diferença.
