# Dossiê: Lead Scorer (build-003)

Como conduzimos o caso, que raciocínio seguimos, onde erramos e o que ficou de resultado.
Este documento conta o **processo**; o produto está em `solution/` e o passo a passo para rodar em `solution/README.md`.

---

## 1. Executive summary

Construímos um lead scorer para vendedores e managers de um CRM de equipamentos (8.800 oportunidades, 30 vendedores ativos, 3 regiões): uma API que recebe os dados de um deal e devolve score, explicação e próxima ação, mais um painel com visão por vendedor e por manager. O achado central não foi um modelo sofisticado, e sim três correções de leitura dos dados: **a chance de ganhar de um deal depende de quanto tempo ele está parado, não do produto nem de "sensação"**; **15,8% dos deals nunca fecham** e quase todas as estatísticas fáceis (win rate de 63%, deal que "sobreviveu" ganha mais) ignoram esse grupo; e **o primeiro score que construímos era 89% preço do produto**, o que mandava o vendedor perseguir o deal mais caro mesmo com 30% de chance. Por isso o produto mostra duas leituras separadas, **valor em jogo** e **chance de fechamento**, e todo número vem com sua definição, população e intervalo de confiança. Importa porque um score que o vendedor não entende ou que parece errado deixa de ser usado, e porque o processo (definições escritas, erros registrados, números sempre de script salvo) é o que permite confiar nos resultados.

## 2. Abordagem

### 2.1 Como enquadramos o problema
O usuário definiu quatro perguntas de negócio e uma regra: **o que é "bom lead" sai dos dados e do histórico, não de sensação**.
1. Em qual lead focar, e por quê?
2. Qual vendedor deve receber os melhores leads?
3. Qual o tempo médio de fechamento?
4. Qual produto mais vende?

Mais um requisito: acompanhar os **dias de cada deal no pipeline**. Combinamos que a IA é o "braço direito" e que **o trabalho é mais pensar do que executar**; as decisões de produto são do usuário.

### 2.2 Como trabalhamos (o método)
Depois de errar no começo (ver seção 4), três regras passaram a valer e valem até hoje:
- **Ritual antes de agir:** (1) a qual das 4 perguntas isso responde; (2) o que os dados são e não são; (3) qual a ficha da métrica; (4) qual a hipótese. Depois executa, compara com a hipótese e registra a diferença.
- **Registro de definições** (`docs/definicoes-de-metricas.md`): cada métrica tem uma única fórmula, uma população e uma função no código. Se mudar, a definição muda primeiro. Foi pedido pelo usuário para que ninguém precise perguntar "como isso foi calculado?".
- **Registro de erros** (`process-log/erros-e-licoes.md`): 18 erros, cada um com causa raiz e regra nova, mais um checklist de 13 itens antes de reportar qualquer número. Todo número citado vem de uma saída de script salva em `docs/`.

### 2.3 A sequência, em fases
| Fase | O que fizemos | Decisão ou virada |
|---|---|---|
| **1. Entender os dados** | Perfil das 5 tabelas, janela de datas, nulos por stage | O dataset só tem fechamentos a partir de 01/03/2017: deals antigos só aparecem se demoraram a fechar (truncamento à esquerda). Definimos uma **coorte completa**: entrada de 01/03 a 30/06/2017 (3.180 deals) |
| **2. Três desfechos, não dois** | Won, Lost e "nunca fecha" | O win rate de 63% ignorava os 15,8% que nunca fecham; a chance real, de ponta a ponta, é 53% |
| **3. Curva de idade** | Para cada dia em Engaging: de todos os deals ainda abertos, quantos ganham, perdem ou travam | O tempo só **reduz** a chance (53% → 36% aos 90 dias). Isso desmontou nossa ideia anterior de "premiar quem sobrevive" |
| **4. Tempo de venda** | Distribuição do ciclo dos ganhos | É **bimodal**: 42% fecham em até 20 dias (média de 8), 58% levam em média 81. Mediana e "tempo médio único" enganam; mostramos os dois grupos |
| **5. O que não importa** | Testamos produto, vendedor, setor, região, conta | O produto **não** muda o tempo de venda (p = 0,83); as colunas de conta têm 68% de nulos nos abertos, então ficaram fora do score |
| **6. Score v1 e produto** | Score = percentil de `preço × chance`; API, painel, testes | Primeiro painel rodando em localhost no Windows |
| **7. Painel de CRM** | Usuário pediu layout maior, gráficos interativos, cara de CRM; pesquisamos layouts | Kanban, tabela, drawer do deal, curva com hover |
| **8. Perfis** | Seletor de vendedor/manager no menu esquerdo; cada um vê só o seu | Escopo aplicado também aos números gerais ("ela veja só os números dela") |
| **9. O usuário questionou o score** | "Está batendo? Um deal está com 100%" | Medimos: **89% do score era preço**. Origem do E15 |
| **10. Duas leituras** | Valor em jogo × chance de fechamento, em quadrantes | Usuário aprovou; o score por valor esperado continua, ao lado das duas leituras |
| **11. KPIs de manager** | Definidos pelo usuário (tempo e conversão por vendedor, receita por vendedor e região, setor e localização) | Seção "Equipe e KPIs" com intervalos de confiança |
| **12. Documentação** | README (setup, lógica, limitações), este dossiê | Etapa atual |

### 2.4 Onde o usuário mudou o rumo
O produto ficou melhor por correções do usuário, não só da IA:
- "Você perdeu o foco nas 4 perguntas" → cada análise passou a apontar a pergunta que responde (E6).
- "Isso reflete a estrutura dos dados, não o uso do vendedor" → um ranking único, em vez de listas de vivos/mortos/Prospecting (E8).
- "Prospecting terá data no produto real" → separar o que o dataset permite calibrar do que o produto precisa aceitar (E9).
- "Seu trabalho é mais pensar do que executar" → o ritual (E14).
- "Esses scores estão muito altos" → a decomposição do score (E15).
- "Por que a amostra individual seria ruído?" → medimos e admitimos que não tínhamos medido (E18).
- "Os dados da Central são o que são; não vamos mudar a lógica por causa disso" → mantivemos a lógica e documentamos a limitação (E17).

## 3. Resultado

### 3.1 As quatro perguntas
**1. Em qual lead focar?** Depende de duas coisas que não devem ser misturadas: o quanto o deal vale e o quanto ele ainda está vivo. O painel cruza as duas. Em 31/12/2017, dos 196 deals vivos (saudáveis ou em risco): **8 estão em "prioridade máxima"** (valor alto e boa chance), **74 em "vale resgatar"** (valor alto, mas esfriando; US$ 368 mil de tabela), 23 em "fechar rápido" e 91 em "baixa prioridade". Quase todo o pipeline vivo é velho, e deal velho perde chance rápido: em risco a partir de 90 dias, provavelmente morto a partir de 117, e nenhum deal do histórico fechou depois de 138.

**2. Qual vendedor deve receber os melhores leads?** O dataset **não sustenta um ranking forte de "melhor vendedor"**. Entre os 30 vendedores ativos, só 2 têm tempo médio de venda fora da margem de erro da empresa, compatível com acaso; as diferenças que parecem grandes na conversão de ponta a ponta são de **região** (a Central parece converter 62,6% contra 50,2% do East e 46,8% do West), mas entre os deals que fecharam as três regiões são iguais (62,6%, 63,1%, 63,3%): a Central tem deals abertos que entraram só depois da nossa janela, então a taxa dela não carrega travados. Resposta honesta: distribuir leads pelo desempenho individual teria base fraca; o painel mostra conversão e tempo por vendedor **com intervalo de confiança** para que o manager decida com a incerteza à vista. [Provável]

**3. Tempo médio de fechamento?** Não existe um número único que represente bem: **42% fecham em até 20 dias (média de 8) e 58% em média 81 (entre 52 e 109)**. A média geral, só como referência, é 50,6 dias (IC 95%: 48,7 a 52,5). O produto não muda esse tempo, então a previsão de fechamento de um deal depende da **idade dele**, não do produto.

**4. Qual produto mais vende?** Por receita, **GTX Pro (US$ 3,51 mi, 729 ganhos)**; por volume, **GTX Basic (915 ganhos)**. Mostramos os dois lado a lado porque a resposta muda conforme a medida.

### 3.2 O que construímos
- **API** (`POST /score` e rotas de resumo): score, tier, chance, valor esperado, quadrante, previsão de fechamento (faixa de dias), fatores, próxima ação e avisos.
- **Painel**: visão geral, pipeline, deals, registro do deal, equipe e KPIs, análises, pontuar deal; perfis de vendedor e manager.
- **Documentação e rastreabilidade**: definições de métricas, scripts de análise reproduzíveis, 48 testes, registro de erros.

### 3.3 Achados que mudaram o desenho
- A chance cai com o tempo parado; deal "sobrevivente" **não** é melhor (E2).
- Um score único escondia que 89% da nota era preço; com as duas leituras o vendedor vê de onde a nota vem (E15).
- Produto não muda o tempo de venda: por isso **não** entregamos "tempo médio por produto" como previsão, e sim a tabela com o veredito (E16).

## 4. Onde a IA errou e como corrigi
| # | O erro | Como apareceu | Correção e regra |
|---|---|---|---|
| E1 | Chamei de "chance de ganhar" um win rate de 63% que ignora os 15,8% que nunca fecham | Ao reconstruir a curva | Todo percentual com denominador; três desfechos sempre |
| E2 | Propus "bônus de sobrevivência" usando só deals que acabaram fechando (informação do futuro) | A curva correta mostrou o contrário | Chance condicionada ao deal **aberto** naquela idade |
| E3 | Li o truncamento da janela do dataset como sinal de negócio | Distribuição de datas | Coorte completa; listar min/max de datas antes de interpretar |
| E4, E18 | Concluí "ruído" ou "sem efeito" sem medir (um teste de baixo poder; uma afirmação sem número) | Ao testar estabilidade; **o usuário perguntou "por quê?"** | "É ruído" só com tamanho de amostra, intervalo e estabilidade |
| E5 | Testes com colunas de 68% de nulos nos abertos | Taxas fora do esperado | Contar linhas perdidas por stage antes de testar |
| E6, E8, E9, E14 | Perdi o foco das perguntas, modelei pela estrutura dos dados, confundi limite do dataset com requisito do produto, agi antes de pensar | **O usuário apontou cada um** | Ritual: objetivo → dados → definição → hipótese |
| E7, E13 | Números do texto diferentes dos do script; mesma pergunta respondida com populações e estatísticas diferentes (mediana de 45 a 57) | Ao conferir | Ficha de cada métrica; nunca mediana sem intervalo; número só de saída de script |
| E10 | Mensagem do produto dizia "ninguém fechou depois de 136 dias" (o histórico vai a 138) | Lendo a saída real, não os testes | Mensagens usam o fato do dataset inteiro; teste compara com a fonte |
| E11 | Com conversão 1,0, 127 dos 164 tier A eram Prospecting (suposição dominando o topo) | Olhando o topo do ranking | Aviso em cada resposta e filtro por stage; parâmetro sem dado não decide sozinho |
| E12 | Score em degraus (oito deals diferentes com a mesma nota) | Abrindo a saída, não os testes (que passavam) | Referência mudou; teste de regressão |
| E15 | Score 100 em deal com 30% de chance, sem explicar | **O usuário: "não está batendo"** | Decomposição valor × chance; depois, as duas leituras |
| E16 | Ia entregar "tempo médio por produto" sem testar se existe | Testando antes | Entregar o resultado (não há diferença) e a tabela |
| E17 | Curva calibrada com travados de só duas das três regiões | Ao escopar o painel por vendedor | **Não corrigido** por decisão do usuário; documentado como limitação |

Padrão: os erros mais caros foram **afirmar algo sem medir** (E4, E16, E18) e **entregar um número sem mostrar seus componentes** (E1, E12, E15). Os testes automáticos pegaram pouco; o que pegou foi abrir a saída real e o usuário olhando o painel.

## 5. Recomendações
1. **Usar o painel por duas leituras, não só o score.** Começar por "prioridade máxima" e fazer uma rodada de ligações nos "vale resgatar" antes de o deal cruzar 90 dias.
2. **Revisar os deals acima de ~117 dias para encerrar ou reativar de propósito**; hoje eles ocupam atenção e quase nunca fecham (o histórico não tem nenhum fechamento depois de 138).
3. **Medir a data de entrada em cada etapa e a conversão de Prospecting para Engaging.** Hoje a conversão é suposição, e é o maior buraco de dados.
4. **Não distribuir leads por "melhor vendedor"** com este histórico; revisar quando houver mais períodos e um teste de estabilidade entre eles.
5. **Validar o score com um backtest** (calibrar até um mês, medir no mês seguinte) antes de usá-lo para decisões de alocação ou comissão.
6. **Para escalar:** banco de dados, login com permissões, escrita no CRM, infraestrutura e telas por perfil (detalhes em `solution/README.md`, seção 4).

## 6. Limitações
- **Sem validação futura:** o score não foi testado em período fora da calibração.
- **Dados provavelmente sintéticos** e com janela truncada; as conclusões valem para este dataset.
- **Valor = preço de tabela**, não o valor negociado.
- **Curva possivelmente otimista para East e West** (E17); magnitude não medida.
- **Prospecting** com conversão assumida; sem etapas intermediárias nem atividades do vendedor.
- **Amostras pequenas** em alguns recortes (GTK 500, vendedores com poucos deals): mostradas com aviso e intervalo, mas continuam frágeis.
- **O seletor de perfil não é segurança**; não há autenticação.
- **Não resolvemos** a pergunta 2 de forma conclusiva: o dado não distingue vendedores além do acaso e da região.
