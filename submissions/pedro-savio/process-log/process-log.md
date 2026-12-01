# Process log: como usei IA no Lead Scorer (build-003)

Este é o lugar do "como conduzimos o trabalho". O que foi construído está em [`../README.md`](../README.md) e em [`../solution/README.md`](../solution/README.md); o registro completo dos erros, em [`erros-e-licoes.md`](./erros-e-licoes.md); as fórmulas, em [`../docs/definicoes-de-metricas.md`](../docs/definicoes-de-metricas.md).

## Ferramentas usadas

| Ferramenta | Para que usei |
|---|---|
| **Claude** (conversa em ambiente com Python, shell e arquivos, na modalidade de agente de código) | Parceiro de raciocínio e de execução durante todo o trabalho: explorar os dados, escrever e rodar scripts de análise, construir a API e o painel, escrever testes e documentação |
| **Conector de dados (Kaggle)** | Baixar o dataset `agungpambudi/crm-sales-predictive-analytics`, com a minha autorização explícita |
| **Python** (`pandas`, `numpy`, `scipy`) | Análises estatísticas: curva de idade, intervalos de confiança (Wilson e bootstrap), teste de permutação, Kruskal-Wallis, Spearman. 17 scripts em `solution/analysis/`, com as saídas usadas nos documentos em `docs/saidas/` |
| **FastAPI + Uvicorn + Pydantic** | A API (`POST /score` e rotas de resumo) |
| **HTML, CSS e JavaScript puros (SVG)** | O painel, sem framework, para rodar com um único comando |
| **Pesquisa na web** | Pesquisar layouts de CRM antes de redesenhar o painel |
| **pytest** | 48 testes, incluindo testes de regressão de erros que a IA cometeu |
| **Playwright + Chrome (headless)** | A IA abria o painel de verdade, clicava e lia o console para conferir o que construiu, em vez de só confiar nos testes |
| **Ponte com o meu computador** | A IA gravava os arquivos direto na minha pasta no Windows para eu ver no localhost |

## Como decompus o problema antes de pedir qualquer coisa

1. **Fixei as perguntas de negócio** antes de abrir os dados: (1) em qual lead focar e por quê; (2) qual vendedor recebe os melhores leads; (3) tempo médio de fechamento; (4) qual produto mais vende. Mais uma regra minha: o que é "bom lead" sai dos **dados e do histórico, não de sensação**, e é preciso acompanhar os **dias de cada deal no pipeline**.
2. **Combinei o papel da IA:** braço direito, não executora cega. Pedi que ela pensasse mais do que executasse: objetivo, o que os dados são e não são, definição da métrica e hipótese antes de qualquer análise (o "ritual").
3. **Exigi rastreabilidade:** uma lista interna de métricas com a fórmula única de cada uma e um registro dos erros da IA, no mesmo dia em que acontecem. Todo número citado vem de uma saída de script salva.

## Workflow, passo a passo

| # | O que fizemos | Decisão ou virada |
|---|---|---|
| 1 | **Entender os dados:** perfil das 5 tabelas, janela de datas, nulos por stage. Eu autorizei o download do dataset | O dataset só tem fechamentos a partir de 01/03/2017: deals antigos só aparecem se demoraram a fechar. Definimos uma **coorte completa**: entrada de 01/03 a 30/06/2017 (3.180 deals) |
| 2 | **Três desfechos, não dois:** Won, Lost e "nunca fecha". Cobrei uma interpretação de dados mais cuidadosa | O win rate de 63% ignorava os 15,8% que nunca fecham; a chance real, de ponta a ponta, é 53% |
| 3 | **Curva de idade:** para cada dia em Engaging, dos deals ainda abertos, quantos ganham, perdem ou travam | O tempo só **reduz** a chance (53% → 36% aos 90 dias). Derrubou a proposta de "premiar quem sobrevive" |
| 4 | **Tempo de venda:** distribuição do ciclo dos ganhos | É **bimodal**: 42% fecham em até 20 dias (média de 8), 58% levam em média 81. Mostramos os dois grupos, nunca uma mediana |
| 5 | **O que não importa:** testamos produto, vendedor, setor, região e conta | O produto **não** muda o tempo de venda (p = 0,83); as colunas de conta têm 68% de nulos nos abertos e ficaram fora do score |
| 6 | **Score v1, API e primeiro painel,** com testes. Pedi um código para rodar no meu computador | Resolvemos juntos os problemas reais do meu Windows (bloqueio do `.bat`, versão do Python, pasta errada) |
| 7 | **Redesenho do painel:** pedi layout de CRM, gráficos com hover, explicação do score e tempo por produto. A IA pesquisou layouts de CRM | Kanban, tabela, registro do deal, curva interativa. O "tempo por produto" não existe nos dados (E16): entregamos o veredito |
| 8 | **Perfis:** seletor de vendedor e manager no menu, cada um vendo só o que é dele, inclusive nos números gerais | Escopo aplicado a todas as telas |
| 9 | **Questionei o score:** vi deals com 100 e disse que não batia | Medimos: **89% do score era preço do produto** (E15) |
| 10 | **Duas leituras:** valor em jogo × chance de fechamento, em quadrantes | Aprovei; o score por valor esperado continua, ao lado das duas leituras |
| 11 | **KPIs de manager,** que eu defini; ajustes de uso ("Conversão geral", popup de deals em risco) | Aba "Equipe e KPIs" com intervalos de confiança |
| 12 | **Documentação e revisão para cortar redundância** | README, process log e registros com cada assunto em um único lugar |

Em números: 19 erros registrados e corrigidos, 17 scripts de análise, 10 arquivos de saída numérica, 48 testes e várias rodadas de ajuste do painel a partir do que eu via no localhost.

## Onde a IA errou e como corrigi

O registro completo, com causa raiz e regra de cada um, está em [`erros-e-licoes.md`](./erros-e-licoes.md) (E1 a E19). Os que mais importam:

| Erro da IA | Como foi detectado | O que mudou |
|---|---|---|
| Chamou de "chance de ganhar" um win rate de 63% que ignora os deals que nunca fecham (E1) | Ao reconstruir a curva de idade | Todo percentual com denominador; três desfechos sempre |
| Propôs premiar deals que "sobrevivem", usando só os que acabaram fechando (E2) | A curva correta mostrou o contrário | Chance condicionada ao deal **aberto** naquela idade |
| Leu o recorte da janela do dataset como sinal de negócio (E3) | Distribuição de datas | Coorte completa; checar min/max de datas antes de interpretar |
| Disse "é ruído" sem medir (E4, E18) | **Eu perguntei "por que seria ruído?"** | "Ruído" ou "sinal" só com amostra, intervalo e estabilidade |
| Perdeu o foco das 4 perguntas, modelou pela estrutura dos dados e agiu antes de pensar (E6, E8, E9, E14) | **Eu apontei cada um** | O ritual: objetivo, dados, definição, hipótese |
| Reportou números diferentes para a mesma pergunta, com populações diferentes (E7, E13) | Ao conferir | Ficha de cada métrica; número só de saída de script salva |
| Score 100 em deal com 30% de chance, sem explicar (E15) | **Eu vi no painel e disse que não batia** | Decomposição e, depois, as duas leituras |
| Ia entregar "tempo médio por produto" sem testar se existe (E16) | Testou antes de implementar | Entregamos o resultado (não há diferença) e a tabela |
| Curva calibrada com deals travados de só duas das três regiões (E17) | Ao escopar o painel por vendedor | **Não corrigido, por decisão minha**; documentado como limitação |
| README dizia que os scripts gravam saídas, mas só imprimem (E19) | Ao revisar a documentação contra o código | Frase corrigida; checklist ganhou um item |

Dois padrões: os erros mais caros foram **afirmar sem medir** e **entregar um número sem mostrar seus componentes**. Os testes automáticos pegaram pouco; o que pegou foi abrir a saída real e eu olhar o painel.

## O que eu adicionei que a IA sozinha não faria

- **Enquadramento de negócio:** as quatro perguntas, a regra de que "bom lead" vem dos dados e a exigência de acompanhar os dias no pipeline. Sem isso, a IA tendia a analisar tudo.
- **Disciplina de processo:** pedi o registro dos erros, a lista de definições de métricas e a regra de pensar antes de executar. Foi isso que impediu os mesmos erros de voltarem.
- **Julgamento de produto:**
  - Apontei que listas separadas de vivos, mortos e Prospecting refletiam a estrutura dos dados, não o uso do vendedor.
  - Lembrei que Prospecting terá data no produto real.
  - Notei que o score parecia alto demais, o que levou à decomposição.
  - Escolhi mostrar duas leituras em vez de esconder a mistura.
- **Decisões sobre os dados:** ao ver a Central com mais deals que entraram depois da janela, decidi **não mudar a lógica** ("não podemos ir contra os dados") e documentar a limitação.
- **Desenho da experiência:** o seletor de conta e o modo manager, o escopo dos números gerais, os KPIs de manager, o rótulo "Conversão geral" e o popup de deals em risco.
- **Cobrança por evidência:** questionar quando uma afirmação vinha sem número, o que gerou os registros E4, E15 e E18; e pedir a revisão para cortar documentos redundantes.
- **Verificação no meu ambiente:** rodar no meu Windows e reportar os erros reais (`py` inexistente, `NaN` no painel, pasta errada), que a IA sozinha não via.

## Evidências

- [x] **Narrativa escrita:** este documento e `erros-e-licoes.md`
- [x] **Saídas reproduzíveis:** `../solution/analysis/` (17 scripts) e `../docs/saidas/`
- [x] **Código testado:** 48 testes em `../solution/tests/`
- [x] **Definições versionadas:** `../docs/definicoes-de-metricas.md`
- [x] **Screenshots do painel** em `screenshots/` (visão geral, popup de risco, registro do deal, pipeline, deals, equipe, análises, pontuar deal e perfil de vendedor)
- [x] **Screenshots da conversa** em `screenshots/chat-01` a `chat-08` (ver tabela abaixo)
- [ ] **Chat export:** não aplicável, o app não permite exportar a conversa; a evidência da conversa são os prints acima
- [x] **Git history:** commits na branch `submission/pedro-savio` do fork

### Prints da conversa

| Print | O que mostra |
|---|---|
| `chat-01-pedido-inicial-e-download.png` | O pedido inicial (repositório, caso `build-003-lead-scorer`, link do dataset) e a primeira tentativa de baixar os dados |
| `chat-02-aprovacao-do-download.png` | Minha autorização para baixar o dataset; a IA admite que o "sim" no chat não liberou a pasta e refaz o pedido |
| `chat-03-bracos-direito-e-4-perguntas.png` | O enquadramento: "braço direito", definir o deal pelos dados e pelo histórico, e as 4 perguntas a medir |
| `chat-04-prospecting-e-tres-grupos.png` | Minha cobrança sobre Prospecting ter data no produto real e sobre os "3 grupos" sem sentido (E8, E9) |
| `chat-05-interpretacao-de-dados-e-ainda-fecham.png` | Cobrança por interpretação de dados melhor e o pedido de levantar o que a IA já sabia e como chegou lá (E1, E2) |
| `chat-06-registro-de-erros.png` | O pedido para registrar os erros e aprender com eles, e a IA ligando isso ao guia de submissão |
| `chat-07-pensar-antes-de-executar.png` | "Seu trabalho é mais pensar do que executar": a mediana oscilando e o ritual que nasceu daí (E13, E14) |
| `chat-08-lista-de-definicoes-e-mediana.png` | O pedido da lista de métricas e a explicação de por que a mediana oscilava |

Os prints cobrem o início do trabalho. O restante (painel, perfis, duas leituras, KPIs de manager) está documentado no workflow acima e no registro de erros.
