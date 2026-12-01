# Erros da IA e lições (registro vivo)

Este arquivo é o registro de onde a IA errou durante o projeto, como o erro foi
detectado, a causa raiz e a regra que passa a valer. Ele alimenta a seção
"Onde a IA errou e como corrigi" do process log da submissão.

**Como é usado:** no início de cada sessão de trabalho, ler este arquivo. Antes
de reportar qualquer número, passar pelo checklist no final. Todo erro novo
entra aqui no mesmo dia, mesmo quando é pequeno.

---

## Erros registrados

### E1. Win rate de base apresentado como "a chance de ganhar" (63,2%)
- **O que aconteceu:** 63,2% é Won/(Won+Lost). Ignora os deals que nunca fecham.
  Na coorte completa (entrada abr–jun/2017, 2.388 deals) 15,3% nunca fecham, e a
  chance de ganhar de ponta a ponta é 52,2%.
- **Como foi detectado:** ao reconstruir a curva de sobrevivência por idade.
- **Causa raiz:** denominador não declarado; os abertos foram tratados como
  "ainda sem resultado" em vez de um desfecho próprio.
- **Regra:** todo percentual vem com denominador explícito. Desfechos sempre em
  três classes: Won, Lost e Aberto/travado.

### E2. "Bônus de sobrevivência" baseado em P(Won | ciclo > X)
- **O que aconteceu:** disse que deals que sobrevivem de 20 a 138 dias ganham
  66–71% e propus premiá-los. Esse número só inclui deals que acabaram fechando.
- **Como foi detectado:** a curva correta (incluindo os que nunca fecham) mostra
  que o tempo aberto só reduz a chance: 49,5% aos 30 dias, 35,6% aos 90, 5,7% aos 120.
- **Causa raiz:** condicionei em informação do futuro (o ciclo só é conhecido
  depois que o deal fecha).
- **Regra:** para deal aberto, usar P(ganhar | aberto na idade X), reconstruída
  com todos os deals abertos naquela idade, inclusive os travados.

### E3. Truncamento à esquerda lido como sinal de negócio
- **O que aconteceu:** "trimestre de entrada" (82% de win em 2016Q4), "histórico
  da conta" (72,8% nos 10 primeiros deals) e o tempo médio de venda (51,8 dias)
  pareciam informação. O dataset só contém fechamentos a partir de 01/03/2017;
  deals de 2016 só aparecem se tiverem ciclo longo (mediana de 92 dias), o que
  infla o win rate (72,8% contra 60,8% na coorte completa) e o ciclo.
- **Como foi detectado:** olhando a distribuição de close_date por mês.
- **Causa raiz:** não verifiquei a janela de seleção do dataset antes de
  interpretar efeitos temporais.
- **Regra:** antes de interpretar qualquer efeito de data, listar min/max de
  engage_date e close_date e perguntar quem entra no dataset. Estatísticas de
  ciclo e de win rate saem só de coortes completas (engage entre 01/03/2017 e
  30/06/2017).

### E4. Diferença entre vendedores chamada de "ruído" com base em um teste de baixo poder
- **O que aconteceu:** o qui-quadrado global deu p=0,26 e concluí que não havia
  efeito. O teste de estabilidade entre metades do tempo mostrou efeito real
  (r=+0,46), porém pequeno (~1 ponto percentual de desvio-padrão).
- **Causa raiz:** "não significativo" foi lido como "ausente".
- **Regra:** nunca concluir "sem efeito" com um único teste. Reportar tamanho do
  efeito e validação fora da amostra (entre períodos).

### E5. Testes sobre colunas de conta com 68% de nulos nos abertos
- **O que aconteceu:** comparei setor, receita e funcionários para o risco de
  travar. As linhas sem conta (quase todas abertas) saem do crosstab, o que
  enviesa o resultado.
- **Como foi detectado:** ao ver "travado" de 3–9% onde o real era ~15%. O erro foi
  apontado ao usuário antes da conclusão.
- **Regra:** antes de qualquer teste com coluna parcialmente nula, contar as
  linhas perdidas por stage.

### E6. Perdi o foco nas 4 perguntas do usuário
- **O que aconteceu:** rodei significância em toda dimensão sem ligar cada
  resultado às perguntas (qual lead, qual vendedor, tempo médio, produto).
- **Regra:** cada análise começa com "qual das 4 perguntas isso responde?" e
  termina com "o que isso muda no produto?".

### E7. Números do texto divergentes dos do script
- **O que aconteceu:** reportei "cerca de 1.260" e depois 1.291 deals acima de
  138 dias; "~110 vivos" e depois 298.
- **Causa raiz:** arredondei de memória em vez de copiar da saída do script.
- **Regra:** todo número no texto vem de uma saída de script salva em
  `docs/`. Nunca de memória.

### E8. Segmentação em "3 grupos" sem sentido de negócio
- **O que aconteceu:** propus vivos, mortos e Prospecting como listas separadas.
  Isso refletia a estrutura dos dados, não o uso do vendedor. O usuário apontou.
- **Regra:** modelar primeiro a decisão do vendedor na segunda-feira de manhã;
  só depois escolher a estrutura. Um ranking único, com deals antigos
  afundando sozinhos, resolve melhor.

### E9. Limitação do dataset confundida com requisito do produto
- **O que aconteceu:** disse que Prospecting "não tem data". É verdade só no
  dataset de calibração. No produto real terá data. O usuário apontou.
- **Regra:** separar sempre "o que o dataset permite calibrar" de "o que o
  produto precisa aceitar".

### E10. Mensagem do produto afirmava "nenhum deal fechou depois de 136 dias"
- **O que aconteceu:** o texto da explicação usou o ciclo máximo da coorte (136) em
  vez do histórico inteiro (138). A afirmação era falsa.
- **Como foi detectado:** ao ler a saída real da API, não pelos testes (que passaram).
- **Regra:** mensagens ao usuário usam o fato do dataset inteiro, não o metadado de
  uma amostra. Todo número na mensagem tem um teste que o compara com a fonte
  (`test_mensagem_usa_maximo_do_historico_inteiro_nao_o_da_coorte`).

### E11. Uma suposição dominou o ranking sem aviso
- **O que aconteceu:** com `prospect_conversion = 1.0`, 127 dos 164 deals de tier A
  eram Prospecting, à frente de deals em Engaging que têm evidência. O dataset não
  registra a conversão de Prospecting para Engaging.
- **Como foi detectado:** olhando o topo do ranking, não só a distribuição agregada.
- **Correção parcial:** filtro por stage no CLI e na API; o aviso já sai em cada
  resposta. **Pendente:** decisão com o usuário sobre o valor padrão.
- **Regra:** depois de qualquer mudança no score, inspecionar o topo do ranking e
  perguntar "o que está dominando aqui, e por quê?". Parâmetro sem dado para
  calibrar nunca deve decidir sozinho a ordem de uma lista.

### E12. Score em degraus (referência só na entrada)
- **O que aconteceu:** o percentil era calculado contra o valor esperado de deals
  recém-entrados. O score só mudava quando o deal cruzava o nível de outro produto:
  oito GTX Plus Pro com 10 a 64 dias tinham todos 88,4.
- **Como foi detectado:** olhando a coluna de score do ranking, não os testes (23
  passavam).
- **Correção:** referência = deals em andamento em qualquer idade (mix de produtos ×
  distribuição de idades). Teste de regressão
  `test_score_decai_continuamente_com_a_idade_no_mesmo_produto`.
- **Regra:** testes que passam de primeira não provam que o resultado faz sentido.
  Sempre abrir a saída real e procurar empates e degraus suspeitos.

### E13. A mesma pergunta respondida com populações e estatísticas diferentes (tempo de venda)
- **O que aconteceu:** citei 48,0/45, 51,8/57, 48,9/49 e 50,6/57 como se fossem a mesma
  medida. Eram quatro populações (Won+Lost; Won do dataset inteiro, truncado; Won
  abr–jun; Won mar–jun) e eu escolhi a mediana, instável nesse tipo de distribuição.
- **Diagnóstico** (`docs/ciclo_numeros.txt`): o ciclo de Won tem dois grupos. 42,2%
  fecham em até 20 dias (média 8,3) e 57,8% levam em média 81,4 dias (p10–p90: 52–109).
  Entre 20 e 60 dias há só ~10% dos Won, e a mediana cai nessa zona rala: cada ponto
  percentual que muda de grupo move a mediana ~4 dias. O IC95% da mediana tem 10 dias
  (51–61) contra 3,8 da média (48,7–52,5). Trocar a coorte de abr–jun para mar–jun
  mexeu 2,6 pontos entre grupos e levou a mediana de 49 para 57.
- **Os dados nunca mudaram. Mudaram o recorte e a estatística.**
- **Regra:** toda métrica tem uma ficha (população, estatística, janela) em
  `docs/definicoes-de-metricas.md` antes de ser citada. Nunca citar mediana sem IC. Com
  dois grupos, reportar os grupos, não um centro. Mudar de população exige declarar
  "mudou de X para Y e por quê".
- **Consequência para o produto:** "tempo médio de venda" deixa de ser um número único.
  O painel mostra os dois grupos.

### E14. Agi antes de consolidar o entendimento
- **O que aconteceu:** fui abrindo cortes e testes um após o outro, sem um mapa de
  objetivo, dados e definição. O usuário apontou que o trabalho é mais pensar do que
  executar.
- **Regra (ritual):** antes de qualquer análise ou código: (1) objetivo, ligado a uma
  das 4 perguntas; (2) o que os dados são e não são; (3) ficha da métrica; (4)
  hipótese do que esperar e por quê. Só então executar, e depois comparar o resultado
  com a hipótese e registrar a diferença.

### Nota: números que mudaram por decisão de método (não é erro)
Ao definir a coorte por regra (a partir do primeiro close_date, 01/03/2017, até
30/06/2017, em vez de abril–junho), o tempo médio de venda foi de 48,9 para 50,6
dias, a mediana de 49 para 57 e os "nunca fecham" de 15,3% para 15,8%. A mediana é
instável porque o ciclo tem dois grupos; usar a média e a divisão entre os grupos
(42% fecham em até 20 dias, 48% só depois de 60). Os números oficiais são os da
coorte por regra, em `docs/ranking_v0.txt` e na rota `/curve`.

### E15 — Score sem decomposição parecia errado
- **O que aconteceu:** o deal GTK 500 (95 dias, em risco, 30% de chance) aparecia com score 100 e tier A. O usuário viu "não está batendo".
- **Causa:** a conta estava certa (US$ 26.768 × 30% = US$ 8.002, o maior valor esperado do histórico: o GTK 500 custa 5× o produto seguinte), mas a nota mistura valor e chance e eu só mostrava o resultado. A mensagem ainda dizia "maior que 100%", um exagero.
- **Correção:** explicar de onde a nota vem (`value_rank` 99,8 vs `chance_rank` 12,9), avisar amostra pequena (9 ganhos do GTK 500) e nunca escrever 100%.
- **Regra:** todo número composto mostra seus componentes. Se o leitor precisa adivinhar por que um número é alto, o erro é meu.

### E16 — Prometer uma medida sem testar se ela existe
- **O que aconteceu:** o pedido era "tempo médio por produto". Antes de implementar, testei: o produto não muda o tempo (p = 0,83; r entre metades = −0,02).
- **Regra:** medir só o que os dados distinguem do acaso. Entregar o resultado (nenhuma diferença) e a tabela, não uma previsão por produto inventada.

### E17 — Curva calibrada com deals travados de só duas das três regiões
- **O que aconteceu:** ao escopar o painel por vendedor, a Central apareceu com 62,6% de ganho ponta a ponta (East 50,2%, West 46,8%). Entre fechados as três regiões são iguais (62,6%, 63,1%, 63,3%).
- **Causa:** os 408 deals abertos da Central entraram só em jul–ago/2017, fora da coorte de mar–jun. A Central entra com seus fechados mas com 0 travados, o que dilui a taxa de "nunca fecham" (15,8% na empresa; 20,5% em East e 26,2% em West).
- **Efeito provável:** a curva superestima a chance de ganhar de deals de East/West em alguns pontos percentuais. [Provável, ainda não corrigido: decisão pendente com o usuário.]
- **Regra:** antes de chamar um número de "da empresa", quebrar por região e ver se todas as partes contribuem com os três desfechos.

### E18 — Afirmei "seria ruído" sem medir
- **O que aconteceu:** disse que a amostra por vendedor seria ruído. O usuário perguntou por quê. Medido: o tamanho da amostra permite mostrar com intervalo; a variação real que apareceu era de região. Ruído dentro de região, sim (r 0,06–0,16).
- **Regra:** "é ruído" ou "é sinal" só sai com número (tamanho, IC, estabilidade). Sem o número, dizer "não sei ainda".

---

## Checklist antes de reportar qualquer número

1. O denominador está escrito? Os três desfechos (Won, Lost, aberto) estão
   separados?
2. A coorte é completa, sem truncamento à esquerda nem à direita?
3. As colunas usadas têm nulos? Quantas linhas saíram, por stage?
4. Há tamanho de efeito e validação em outro período, além do p-valor?
5. O número foi copiado de uma saída de script salva?
6. Qual das 4 perguntas do usuário isso responde, e o que muda no produto?
7. Isso é limitação do dataset ou requisito do produto? (E9)
8. Se me corrigiram: o erro foi registrado neste arquivo?
9. Abri a saída real (topo do ranking, empates, degraus) e não só os testes? (E11, E12)
10. Antes de agir segui o ritual (objetivo → dados → definição → hipótese)? (E14)
11. A métrica tem linha em `docs/definicoes-de-metricas.md` (uma função, uma população) e, se for média/mediana, tem IC? (E13)
12. Quebrei por região/equipe antes de chamar o número de "da empresa"? (E17)
13. Afirmei "ruído" ou "sinal" com tamanho de amostra, IC e estabilidade? (E18)
