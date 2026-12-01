# Lead Scorer: priorização de deals para vendedores e managers

API + painel que recebem os dados de um deal e devolvem **score, explicação e próxima ação**, e que acompanham as métricas do vendedor e da equipe.
Desafio: `build-003-lead-scorer`. Dados: Kaggle `agungpambudi/crm-sales-predictive-analytics` (CC0, provavelmente sintéticos).

Este documento tem quatro partes: [1. Setup](#1-setup), [2. O que cada tela quer dizer](#2-o-que-cada-tela-quer-dizer), [3. Lógica do score](#3-lógica-do-score) e [4. Limitações](#4-limitações-e-o-que-falta-para-escalar).
Para o raciocínio e a condução do trabalho, veja `../process-log/process-log.md`; para cada métrica e sua fórmula, `../docs/definicoes-de-metricas.md`; para os erros cometidos e as correções, `../process-log/erros-e-licoes.md`.

---

## 1. Setup

### O que será baixado
| Item | Origem | Tamanho aproximado | Para quê |
|---|---|---|---|
| Pacotes Python: `fastapi`, `uvicorn`, `pandas`, `numpy`, `pydantic` (e as dependências deles) | PyPI, via `pip` | algumas dezenas de MB, dentro da pasta `.venv` | rodar a API e o painel |
| `pytest`, `httpx` (opcional) | PyPI | pequeno | rodar os testes |
| `scipy` (opcional) | PyPI | ~40 MB | só para os scripts de `analysis/`, que reproduzem os testes estatísticos |

Nada mais é baixado. Os 5 CSVs do dataset já estão em `data/` (648 KB), então **não é preciso baixar nada do Kaggle nem ter conta lá**. O painel não faz chamadas externas e funciona sem internet depois da instalação.

### Pré-requisito
Python **3.10 ou mais novo**. Os 48 testes foram executados no Python 3.13.18. Em versões muito recentes, algum pacote pode ainda não ter instalador pronto; se o `pip install` falhar, instale o Python 3.12 ou 3.13 e refaça o `venv`.

### Windows (PowerShell), dentro da pasta `solution`
```powershell
cd caminho\para\lead-scorer\solution
py -3 -m venv .venv                      # se "py" não existir, use: python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn leadscorer.api:app --host 127.0.0.1 --port 8000
```
Abra **http://127.0.0.1:8000** no navegador. Para parar: `Ctrl+C`.
Atalho: dois cliques em `run.bat` faz os três passos e abre o navegador (alguns Windows bloqueiam `.bat`; nesse caso use os comandos acima).

### Linux / Mac, dentro da pasta `solution`
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn leadscorer.api:app --host 127.0.0.1 --port 8000
```
Atalho: `./run.sh`.

### URLs
| URL | O que é |
|---|---|
| http://127.0.0.1:8000 | painel (local) |
| https://soothing-delight-production-11179f42.up.railway.app | demonstração online (Railway), os mesmos dados. O seletor de perfil não é segurança |
| http://127.0.0.1:8000/docs | documentação interativa da API (Swagger), dá para testar `POST /score` ali |
| http://127.0.0.1:8000/health | verificação de que o servidor está de pé |

### Depois de alterar qualquer arquivo
O servidor roda sem recarga automática: pare (`Ctrl+C`), suba de novo e aperte `Ctrl+F5` no navegador. Se o painel mostrar o aviso "servidor está com o código antigo", é isso.

### Testes (opcional)
```powershell
.venv\Scripts\python -m pip install pytest httpx
.venv\Scripts\python -m pytest -q          # 48 testes; rode de dentro da pasta solution
```

### Outras formas de usar
- **Linha de comando** (ranking de segunda-feira): `python -m leadscorer.cli --as-of 2017-12-31 --agent "Darcel Schlecht" --top 15`
- **Deploy (ex.: Railway, Render, Fly.io)**: o `Dockerfile` desta pasta instala as dependências e sobe o `uvicorn` em `0.0.0.0`, na porta da variável `PORT` (padrão 8000); o `railway.json` aponta para ele e usa `/health` como verificação. No serviço, aponte o *Root Directory* para a pasta que contém este `solution/` (`submissions/pedro-savio/solution`). Local: `docker build -t leadscorer .` e `docker run -p 8000:8000 leadscorer`.
- **Outra pasta de dados**: variável de ambiente `LEADSCORER_DATA` apontando para uma pasta com os mesmos 5 CSVs.
- **Reproduzir as análises**: `pip install scipy` e `python -I analysis/<script>.py data` (cada script imprime seus números no terminal; as saídas que usamos nos documentos estão salvas em `../docs/saidas/`).

### API
| Rota | Função |
|---|---|
| `POST /score` | recebe um deal (`product`, `deal_stage`, `engage_date`, `as_of`, opcionais `sales_agent`, `account`) e devolve score, tier, chance, valor esperado, quadrante, previsão de fechamento, fatores, próxima ação e avisos |
| `GET /pipeline` | todos os deals abertos já pontuados |
| `GET /summary?sales_agent=&manager=` | tempo até ganhar, conversão, produtos e saúde do pipeline, por escopo |
| `GET /manager-kpis?sales_agent=&manager=` | KPIs de vendedor, região, setor e localização |
| `GET /curve`, `GET /filters`, `GET /health` | curva de idade, listas de filtros, saúde |

Exemplo:
```bash
curl -X POST http://127.0.0.1:8000/score -H "Content-Type: application/json" \
  -d '{"product":"GTX Pro","deal_stage":"Engaging","engage_date":"2017-10-15","as_of":"2017-12-31"}'
```

---

## 2. O que cada tela quer dizer

**Menu à esquerda: seletor de perfil.** A pessoa escolhe quem ela é (vendedor ou manager) e passa a ver só o que está sob a responsabilidade dela; o manager vê os vendedores da equipe. O botão "Mudar para manager/vendedor" alterna entre os dois perfis, e a escolha fica guardada no navegador. Os filtros do topo (vendedor, manager, região, produto) somem quando há perfil, porque o perfil já é o filtro.

| Tela | Pergunta que ela responde | Como ler |
|---|---|---|
| **Visão geral** | "Onde eu foco hoje?" | Quatro cartões: valor esperado do pipeline vivo, **Deals em risco** (clique para ver quais), **Conversão geral** (ganhos ÷ todos os deals do perfil, com intervalo de confiança) e **Tempo até ganhar** (dois ritmos). Abaixo, o quadro **Onde focar** (valor × chance, clique no quadrante), o **Foco da semana** (6 deals de maior valor esperado), a saúde do pipeline, o produto que mais vende e a curva de quanto o tempo mata um deal |
| **Pipeline** | "Em que situação estão meus deals?" | Quadro em colunas por **situação pela idade** (saudável, em risco, provavelmente morto, Prospecting, fora do histórico). Não são etapas do funil: o dataset não registra etapas intermediárias |
| **Deals** | "Quais são todos, em ordem?" | Tabela ordenável: prioridade (score e tier), chance de fechamento, valor em jogo, valor esperado, previsão de fechamento, leitura (quadrante) e situação. Clique numa linha para abrir o registro do deal |
| **Registro do deal** (painel lateral) | "Por que esse deal tem essa nota e o que eu faço?" | Explicação em texto, as duas leituras com barras, a previsão de fechamento (faixa de dias e datas), os fatores, a **próxima ação** e os avisos (amostra pequena, deal fora do histórico) |
| **Equipe e KPIs** | "Como está cada vendedor, região e setor?" | Receita e conversão por vendedor, tempo médio de venda por vendedor com intervalo de confiança, produto que cada um mais vende (em volume e em valor), receita por região (com série mensal), setor que mais compra cada produto, setor e localização que mais trazem receita. As setas ▲▼ só aparecem quando o intervalo de confiança inteiro fica de um lado da média da empresa |
| **Análises** | "Posso confiar nesses números?" | Curva de idade interativa (passe o mouse para ver cada dia), distribuição do tempo até ganhar, e a tabela de tempo por produto com o veredito de que **o produto não muda o tempo de venda** |
| **Pontuar deal** | "E um deal que ainda não está no dataset?" | Formulário que chama o mesmo `POST /score` que um CRM chamaria |

Convenções: valores em dólar; "chance de ganhar" sempre de ponta a ponta (ganhos ÷ todos os deals), nunca só entre fechados, que aparece rotulado como "entre fechados"; deals "provavelmente mortos" e "fora do histórico" afundam sozinhos no ranking.

---

## 3. Lógica do score

A nota combina duas perguntas diferentes, que o painel mostra **separadas**:

### Passo 1. Chance de ganhar, pela idade do deal
Para cada idade `a` (dias em Engaging), olhamos todos os deals do histórico que ainda estavam abertos naquela idade e contamos quantos ganharam depois, quantos perderam e quantos **nunca fecharam**. Esses deals que nunca fecham entram no denominador; sem eles a chance fica inflada (erro E1/E2 do log).
- Coorte de calibração: deals que entraram em Engaging de 01/03/2017 a 30/06/2017 (3.180 deals: 1.686 ganhos, 991 perdas e 503 que nunca fecham, 15,8%).
- Chance de ganhar: 53% no dia 0, 36% aos 90 dias, quase zero perto dos 138 dias.
- **Em risco** a partir de 90 dias (menos da metade dos deals daquela idade ainda fecha). **Provavelmente morto** a partir de 117 dias (menos de 10% ainda fecha). **Fora do histórico** acima de 138 dias (nenhum deal do dataset fechou depois disso).
- A chance **não depende do produto**: testamos e o produto não muda o tempo nem a taxa de forma distinguível do acaso (Kruskal-Wallis, p = 0,83).

### Passo 2. Valor do deal
Preço de tabela do produto (`products.csv`), de US$ 55 (MG Special) a US$ 26.768 (GTK 500).

### Passo 3. Valor esperado e score (0 a 100)
`valor esperado = preço de tabela × chance de ganhar na idade atual`.
`score = posição do valor esperado entre os deals em andamento do histórico` (percentil; referência = mix de produtos × distribuição de idades). **Tier A** ≥ 70, **B** ≥ 35, **C** abaixo. Deal provavelmente morto ou fora do histórico é sempre C.

### Por que são duas leituras
Medimos o que determina o score: **89% vem do preço do produto e 11% da chance** (correlação de Spearman do score com o preço 0,93, com a chance 0,25), porque o preço varia 487 vezes entre produtos e a chance, 7 vezes entre idades. Consequência: um deal novo de GTX Plus Pro tira 100 e um de MG Special tira 20, com a mesma chance de 53%, e 37 dos 39 deals tier A são GTX Pro ou GTX Plus Pro. Um número único escondia isso. Por isso cada deal mostra:

| Leitura | O que mede | Como é calculada |
|---|---|---|
| **Valor em jogo** | o quanto o produto vale | % do mix de produtos com preço menor (`value_rank`) |
| **Chance de fechamento** | o quanto o deal ainda está vivo | % dos deals em andamento com chance de ganhar menor (`chance_rank`) |

O **quadrante** cruza as duas com corte na mediana (50):

| | chance alta | chance baixa |
|---|---|---|
| **valor alto** | Prioridade máxima: comece por aqui | Vale resgatar: caro, mas esfriando; vale uma ligação |
| **valor baixo** | Fechar rápido: barato, mas saudável | Baixa prioridade |

O score por valor esperado continua existindo (é o que ordena a lista e define o tier); o quadrante é a segunda leitura ao lado, para o vendedor enxergar de onde a nota vem.

### Previsão de fechamento e próxima ação
- **Previsão (se for ganho)**: dos Won da coorte que já tinham a idade atual, os dias que faltavam até fechar. Mostramos a faixa de 25% a 75% e a chance de fechar em até 30 dias, não um ponto, porque o ciclo tem dois ritmos (42% fecham em até 20 dias, média de 8; 58% levam em média 81, de 52 a 109).
- **Próxima ação**: texto derivado da situação do deal e do que domina a nota (valor ou chance).
- **Tempo médio de venda**: nunca um número único. Mostramos os dois grupos e a média geral (50,6 dias, IC 95% de 48,7 a 52,5) só como referência.

### Prospecting
O dataset não registra se e quando um Prospecting vira Engaging. A conversão assumida é 1,0 (`prospect_conversion` em `ScoringConfig`), uma **suposição**, sinalizada nos avisos. Prospecting não entra no quadrante, por não ter idade.

---

## 4. Limitações e o que falta para escalar

### O que a ferramenta já faz
Observa o score de cada deal e mostra de onde ele vem; direciona o vendedor (próxima ação, previsão de fechamento, em quais deals focar, quais estão em risco); e acompanha as métricas, tanto individuais (conversão, tempo de venda, produto que mais vende, receita) quanto da equipe (por vendedor, região, setor e localização).

### O que ela não faz (precisaria para virar produto)
| Falta | Hoje | O que seria necessário |
|---|---|---|
| **Banco de dados** | lê CSVs na subida do servidor; nada é gravado | banco relacional, com carga incremental dos deals |
| **Mover cartões do kanban** e **atualizar status** | o quadro é só leitura | gravar mudanças de situação e propagar para o CRM |
| **Editar deals no CRM** | não há escrita | integração bidirecional com o CRM (API ou webhooks) |
| **Tela de login** | o seletor de perfil é uma conveniência de tela, **não é segurança**: a API devolve todos os dados a quem chamar | autenticação, perfis e permissões aplicados no servidor |
| **Infraestrutura** | um processo local, sem recarga automática | container, deploy, cache, logs, monitoramento, reprocessamento periódico da curva |
| **Separação das telas por tipo de usuário** | as mesmas abas para vendedor e manager, com escopo diferente | navegação e telas próprias de vendedor, manager e diretor |

### Limitações dos dados e do método (o que não conseguimos resolver ou verificar)
- **Não há validação contra o futuro.** O score é calibrado no histórico e foi inspecionado por casos e por testes, mas não medimos se ele acerta quem vai fechar em um período que não usou para calibrar. [Seguro]
- **Preço de tabela, não valor negociado.** O valor em jogo usa o preço do produto; o desconto real não é conhecido para deals abertos.
- **A curva pode ser otimista para East e West.** Os 408 deals abertos da Central entraram só em jul–ago/2017, fora da coorte; a Central contribui com fechados, mas sem deals travados, o que reduz a taxa de "nunca fecham" da curva. A direção do efeito é provável; a magnitude não foi medida. Mantivemos a lógica porque é o que os dados mostram.
- **Prospecting** usa conversão assumida (suposição declarada).
- **Sem etapas intermediárias, sem atividades.** Só há Prospecting, Engaging, Won e Lost. Nenhum sinal de comportamento (e-mails, reuniões) entra no score.
- **Amostras pequenas** (por exemplo GTK 500, com 15 ganhos; vendedores com poucos deals) saem rotuladas e com intervalo de confiança; as diferenças entre vendedores são pequenas perto do acaso.
- **Dados provavelmente sintéticos.** Conclusões de negócio (por exemplo, "o produto não muda o tempo de venda") valem para este dataset, não necessariamente para uma operação real.
- **Data de referência** do dataset é 31/12/2017; em `POST /score` o padrão é "hoje".
