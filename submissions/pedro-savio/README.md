# Submissão — Pedro Henrique Pires Savio — Challenge 003 (Lead Scorer)

## Sobre mim

- **Nome:** Pedro Henrique Pires Savio
- **LinkedIn:** https://www.linkedin.com/in/peagasavio/
- **Challenge escolhido:** `build-003-lead-scorer` (Vendas / RevOps)

---

## Mapa dos documentos

Cada assunto vive em um só lugar; os demais documentos apontam para ele.

| Quero saber... | Leia |
|---|---|
| O resumo, os resultados e as recomendações | este README |
| Ver o painel rodando | [demonstração online](https://soothing-delight-production-11179f42.up.railway.app) |
| Como rodar, o que cada tela significa, a lógica do score e as limitações completas | [`solution/README.md`](./solution/README.md) |
| Como a IA foi usada: ferramentas, as 12 fases do trabalho, erros e o que eu adicionei | [`process-log/process-log.md`](./process-log/process-log.md) |
| Cada erro da IA, com causa raiz e regra (E1 a E19) | [`process-log/erros-e-licoes.md`](./process-log/erros-e-licoes.md) |
| A fórmula, a população e o código de cada métrica | [`docs/definicoes-de-metricas.md`](./docs/definicoes-de-metricas.md) |
| Os números brutos que sustentam os documentos | [`docs/saidas/`](./docs/saidas/) |

---

## Executive Summary

Construí um lead scorer funcional para vendedores e managers: uma API (`POST /score`) que recebe os dados de um deal e devolve score, explicação e próxima ação, e um painel com perfis de vendedor e manager que acompanha as métricas individuais e do time. O achado central foi de leitura dos dados, não de modelo: a chance de ganhar depende de **quanto tempo o deal está parado** (53% no dia 0, 36% aos 90 dias), **15,8% dos deals nunca fecham** (o "win rate de 63%" ignora esse grupo), e o produto **não** muda o tempo de venda. O primeiro score que montei era **89% preço do produto**; por isso o painel mostra duas leituras separadas, **valor em jogo** e **chance de fechamento**. A recomendação principal: usar as duas leituras (começar pela "prioridade máxima" e ligar para os "vale resgatar" antes de cruzarem 90 dias) e validar o score com um backtest antes de usá-lo para alocar leads.

---

## Solução

### Demonstração online

**https://soothing-delight-production-11179f42.up.railway.app**

É uma demonstração com os dados do dataset (provavelmente sintéticos). O seletor de perfil do menu é uma conveniência de tela, **não é segurança**: qualquer pessoa com o link vê todos os dados. O serviço pode ficar fora do ar; se isso acontecer, rode localmente (abaixo).

### Como rodar (resumo)

```bash
cd solution
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt        # Windows: .venv\Scripts\python
.venv/bin/python -m uvicorn leadscorer.api:app --host 127.0.0.1 --port 8000
```
Abra http://127.0.0.1:8000. Os CSVs já estão em `solution/data/`, não é preciso baixar nada do Kaggle. Setup completo (Windows, Linux/Mac, o que é baixado, testes), lógica do score, significado de cada tela e limitações: [`solution/README.md`](./solution/README.md).

### Abordagem

Fixei quatro perguntas de negócio e uma regra: o que é "bom lead" sai dos dados e do histórico, não de sensação. Antes de cada análise, a IA e eu seguíamos um ritual (objetivo, o que os dados são e não são, definição da métrica, hipótese), com uma lista de definições de métricas e um registro dos erros da IA. A sequência completa, em 12 fases, está no [process log](./process-log/process-log.md#workflow-passo-a-passo).

### Resultados / Findings

| Pergunta | Resposta |
|---|---|
| **Em qual lead focar?** | Depende de duas coisas que não devem ser misturadas: valor e chance. Em 31/12/2017, dos 196 deals vivos: **8 em prioridade máxima**, **74 em "vale resgatar"** (US$ 368 mil de tabela, esfriando), 23 em "fechar rápido", 91 em baixa prioridade. Em risco a partir de 90 dias, provavelmente morto a partir de 117, e nenhum deal do histórico fechou depois de 138 |
| **Qual vendedor deve receber os melhores leads?** | O dataset **não sustenta um ranking forte de "melhor vendedor"**: só 2 de 30 têm tempo de venda fora da margem de erro da empresa, e a diferença aparente entre regiões vem de a Central não ter deals travados na janela de calibração. O painel mostra conversão e tempo por vendedor com intervalo de confiança. Pergunta não resolvida de forma conclusiva |
| **Tempo médio de fechamento?** | Não existe um número único: **42% fecham em até 20 dias (média de 8) e 58% em média 81 dias (52 a 109)**. Média geral de referência: 50,6 dias (IC 95%: 48,7 a 52,5) |
| **Qual produto mais vende?** | Por receita, **GTX Pro (US$ 3,51 mi, 729 ganhos)**; por volume, **GTX Basic (915 ganhos)** |

**O painel** (mais telas em [`process-log/screenshots/`](./process-log/screenshots/)):

![Visão geral](./process-log/screenshots/01-visao-geral.png)

![Registro do deal](./process-log/screenshots/03-registro-do-deal.png)

![Equipe e KPIs](./process-log/screenshots/06-equipe-e-kpis.png)

**Como o score é calculado.** Chance de ganhar pela idade do deal (incluindo os que nunca fecham) × preço de tabela = valor esperado; o score é o percentil desse valor entre os deals em andamento. Como 89% do score vinha do preço, cada deal mostra também o **valor em jogo** e a **chance de fechamento** separadas e um quadrante (prioridade máxima, vale resgatar, fechar rápido, baixa prioridade). Detalhes em [`solution/README.md`](./solution/README.md#3-lógica-do-score).

### Recomendações

1. **Usar as duas leituras, não só o score.** Começar por "prioridade máxima" e fazer uma rodada de ligações nos "vale resgatar" antes de o deal cruzar 90 dias.
2. **Revisar os deals acima de ~117 dias** para encerrar ou reativar de propósito: ocupam atenção e quase nunca fecham.
3. **Registrar a data de entrada em cada etapa e a conversão de Prospecting para Engaging.** Hoje essa conversão é suposição, o maior buraco de dados.
4. **Não distribuir leads por "melhor vendedor"** com este histórico.
5. **Validar o score com um backtest** (calibrar até um mês, medir no seguinte) antes de usá-lo em alocação ou comissão.
6. **Para escalar:** banco de dados, login com permissões, escrita no CRM, infraestrutura e telas por perfil.

### Limitações

- **Sem validação contra o futuro:** o score não foi testado em período fora da calibração.
- **Dados provavelmente sintéticos** e com janela truncada; valor = preço de tabela, não o valor negociado.
- **Curva possivelmente otimista para East e West** (a Central não tem deals travados na janela). Mantive a lógica porque é o que os dados mostram.
- **Prospecting** usa conversão assumida (1,0): os cartões de Prospecting no quadro vêm com essa suposição.
- **Sem banco de dados, login, escrita no CRM ou infraestrutura:** o seletor de perfil não é segurança (a API devolve todos os dados).

Lista completa, com o que falta para escalar: [`solution/README.md`](./solution/README.md#4-limitações-e-o-que-falta-para-escalar).

---

## Process Log — Como usei IA

> Versão completa, com a tabela das 12 fases: [`process-log/process-log.md`](./process-log/process-log.md). Erros: [`process-log/erros-e-licoes.md`](./process-log/erros-e-licoes.md).

### Ferramentas usadas

| Ferramenta | Para que usou |
|------------|--------------|
| Claude (ambiente com Python, shell e arquivos) | Parceiro de raciocínio e execução: exploração dos dados, scripts de análise, API, painel, testes e documentação |
| Conector de dados (Kaggle) | Baixar o dataset, com minha autorização |
| Python (`pandas`, `numpy`, `scipy`) | Curva de idade, intervalos de confiança, testes estatísticos (17 scripts em `solution/analysis/`) |
| FastAPI + HTML/CSS/JS puros | API e painel |
| Pesquisa na web | Layouts de CRM, antes de redesenhar o painel |
| pytest + Playwright (Chrome headless) | 48 testes; a IA abria o painel de verdade para conferir o que construiu |

### Workflow

1. Fixei as 4 perguntas e a regra "dados, não sensação"; combinei que a IA pensa antes de executar.
2. Entendemos os dados (coorte completa) e corrigimos a leitura: o win rate de 63% ignorava os deals que nunca fecham.
3. Curva de idade, tempo de venda (dois ritmos) e testes do que não importa (produto, vendedor, setor, conta).
4. Score v1, API e painel rodando no meu Windows; depois redesenho, perfis, duas leituras e KPIs de manager, cada passo puxado por algo que eu vi ou pedi.
5. Documentação e revisão para cortar redundância.

### Onde a IA errou e como corrigi

19 erros registrados. Três exemplos:
- **"É ruído" sem medir (E4, E18):** eu perguntei "por que seria ruído?"; passou a valer "ruído" ou "sinal" só com amostra, intervalo e estabilidade.
- **Score 100 em deal com 30% de chance (E15):** eu vi no painel; medimos que 89% do score era preço e passamos a mostrar duas leituras separadas.
- **Curva com deals travados de só duas regiões (E17):** decisão minha de não mudar a lógica e documentar a limitação.

### O que eu adicionei que a IA sozinha não faria

- O enquadramento de negócio (4 perguntas, "dados, não sensação", dias no pipeline) e a disciplina de processo (registro de erros, lista de definições, pensar antes de executar).
- Julgamento de produto: listas separadas de vivos e mortos refletiam a estrutura dos dados, não o uso do vendedor; o score parecia alto demais; escolhi duas leituras.
- Decisões sobre os dados (manter a lógica com a Central) e o desenho da experiência (perfis, KPIs de manager).
- Verificação no meu Windows, com erros reais de ambiente que a IA não via.

---

## Evidências

- [x] Narrativa escrita (`process-log/process-log.md`, `process-log/erros-e-licoes.md`)
- [x] Screenshots do painel (`process-log/screenshots/`)
- [x] Código testado (48 testes) e análises reproduzíveis (`solution/analysis/`, `docs/saidas/`)
- [x] Screenshots das conversas com IA (`process-log/screenshots/chat-01` a `chat-08`)
- [ ] Chat export: não aplicável, o app não permite exportar a conversa; a evidência da conversa são os prints acima
- [x] Git history (commits na branch `submission/pedro-savio`)

---

_Submissão enviada em: 01/12/2026_
