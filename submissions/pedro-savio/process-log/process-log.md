# Process log: como usei IA no Lead Scorer (build-003)

> Rascunho para validação. Escrito em primeira pessoa, a partir do que aconteceu na conversa. Os números vêm de `docs/` e do código; as evidências estão listadas no final.

## Ferramentas usadas

| Ferramenta | Para que usei |
|---|---|
| **Claude** (conversa em ambiente com Python, shell e arquivos, na modalidade de agente de código) | Parceiro de raciocínio e de execução durante todo o trabalho: explorar os dados, escrever e rodar scripts de análise, construir a API e o painel, escrever testes e documentação |
| **Conector de dados (Kaggle)** | Baixar o dataset `agungpambudi/crm-sales-predictive-analytics`, com a minha autorização explícita |
| **Python** (`pandas`, `numpy`, `scipy`) | Análises estatísticas: curva de idade, intervalos de confiança (Wilson e bootstrap), teste de permutação, Kruskal-Wallis, Spearman. Cada análise virou um script em `solution/analysis/` (17 scripts) com a saída salva em `docs/` |
| **FastAPI + Uvicorn + Pydantic** | A API (`POST /score` e rotas de resumo) |
| **HTML, CSS e JavaScript puros (SVG)** | O painel, sem framework, para rodar com um único comando |
| **Pesquisa na web** | Pesquisar layouts de CRM antes de redesenhar o painel |
| **pytest** | 48 testes, incluindo testes de regressão de erros que a IA cometeu |
| **Playwright + Chrome (headless)** | A IA abria o painel de verdade, clicava e lia o console para conferir o que construiu, em vez de só confiar nos testes |
| **Ponte com o meu computador** | A IA gravava os arquivos direto na minha pasta no Windows para eu ver no localhost |

## Como decompus o problema antes de pedir qualquer coisa

1. **Fixei as perguntas de negócio** antes de abrir os dados: (1) em qual lead focar e por quê; (2) qual vendedor recebe os melhores leads; (3) tempo médio de fechamento; (4) qual produto mais vende. Mais uma regra minha: o que é "bom lead" sai dos **dados e do histórico, não de sensação**, e é preciso acompanhar os **dias de cada deal no pipeline**.
2. **Combinei o papel da IA:** braço direito, não executora cega. Pedi que ela pensasse mais do que executasse: objetivo, o que os dados são e não são, definição da métrica e hipótese antes de qualquer análise.
3. **Exigi rastreabilidade:** uma lista interna de métricas com a fórmula única de cada uma (`docs/definicoes-de-metricas.md`) e um registro dos erros da IA, no mesmo dia em que acontecem.

## Workflow, passo a passo

1. **Entender os dados.** A IA perfilou as 5 tabelas. Eu dei a aprovação para baixar o dataset. Descobrimos que o dataset só tem fechamentos a partir de 01/03/2017 (truncamento), então definimos uma coorte completa.
2. **Revisar a leitura dos dados.** A IA apresentou um win rate de 63% como "chance de ganhar". Eu cobrei uma interpretação de dados mais cuidadosa, e a reconstrução mostrou que 15,8% dos deals nunca fecham e que a chance real é 53%.
3. **Curva de idade.** A chance de ganhar por dias em Engaging, contando os deals que travam. Isso derrubou uma proposta da própria IA ("premiar quem sobrevive").
4. **Tempo de venda.** O ciclo é bimodal (42% em até 20 dias; 58% em média 81). Passamos a reportar os dois grupos, nunca uma mediana.
5. **O que não importa.** Testes de produto, vendedor, setor, região e conta, sempre com tamanho de efeito e estabilidade entre períodos, não só p-valor.
6. **Score v1 e primeira versão do produto**, com testes. Pedi um código para rodar no meu computador e a IA entregou scripts para Windows; resolvemos juntos os problemas de ambiente (bloqueio do `.bat`, versão do Python, pasta errada).
7. **Redesenho do painel.** Pedi layout de CRM, gráficos com hover, explicação do score e tempo por produto. A IA pesquisou layouts de CRM e refez o painel (kanban, tabela, registro do deal, curva interativa).
8. **Perfis.** Pedi um seletor de conta (vendedor e manager) no menu, com cada pessoa vendo só o que é dela, inclusive nos números gerais.
9. **Questionar o score.** Vi deals com score 100 e disse que as notas estavam altas demais. A IA mediu: **89% do score era preço do produto**. Aprovei a ideia de mostrar duas leituras separadas: valor em jogo e chance de fechamento.
10. **KPIs de manager.** Eu defini a lista (tempo e conversão por vendedor, produto mais vendido por vendedor, receita por vendedor e por região, setor e localização que mais trazem receita). A IA implementou com intervalos de confiança.
11. **Ajustes de uso.** Troquei o rótulo "Chance de ganhar · nome" por "Conversão geral", e pedi o popup de "Deals em risco".
12. **Documentação e dossiê.** README (setup, lógica, limitações), dossiê e este process log.

Iterações: 18 erros registrados e corrigidos, 17 scripts de análise, 10 arquivos de saída numérica em `docs/`, 48 testes, e várias rodadas de ajuste do painel a partir do que eu via no localhost.

## Onde a IA errou e como corrigi

O registro completo, com causa raiz e regra de cada um, está em [`erros-e-licoes.md`](./erros-e-licoes.md) (E1 a E18). Os que mais importam:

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
- **Cobrança por evidência:** questionar quando uma afirmação vinha sem número, o que gerou os registros E4, E15 e E18.
- **Verificação no meu ambiente:** rodar no meu Windows, reportar os erros reais (`py` inexistente, `NaN` no painel, pasta errada), que a IA sozinha não via.

## Evidências

- [x] **Narrativa escrita:** este documento, `erros-e-licoes.md` e `../docs/dossie.md`
- [x] **Saídas reproduzíveis:** `../solution/analysis/` (17 scripts) e `../docs/*_numeros.txt`
- [x] **Código testado:** 48 testes em `../solution/tests/`
- [x] **Definições versionadas:** `../docs/definicoes-de-metricas.md`
- [ ] **Chat export** da conversa (a gerar no app)
- [x] **Screenshots do painel** em `screenshots/` (visão geral, popup de risco, registro do deal, pipeline, deals, equipe, análises, pontuar deal e perfil de vendedor)
- [ ] **Screenshots da conversa** (a adicionar em `screenshots/`)
- [ ] **Git history**, a partir do primeiro commit no fork
