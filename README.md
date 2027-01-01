# Olist Data Platform

Plataforma de dados de e-commerce construída de ponta a ponta sobre o dataset público da Olist (98.666 pedidos, 112.650 itens e R$ 13,59 mi em faturamento), evoluindo do dado bruto até IA conversacional e alertas automatizados em 5 capítulos integrados. Cada pasta deste repositório representa um capítulo evolutivo da mesma arquitetura, aproveitando o que a etapa anterior construiu.

## Sobre o projeto

Em um marketplace real, os dados nascem fragmentados em diferentes sistemas e formatos: pedidos, itens, pagamentos, clientes, vendedores, produtos e avaliações em texto livre. Isoladas, essas tabelas não respondem às dúvidas da operação nem apoiam decisões estratégicas.

Este projeto documenta a construção completa de uma plataforma moderna de dados sobre o ecossistema da Olist. A jornada começa com ingestão e modelagem dimensional em nuvem (**BigQuery**), evolui para uma arquitetura Medalhão com governança e qualidade de dados (**Databricks Lakehouse**), incorpora dados semiestruturados via NoSQL (**MongoDB**), adiciona uma camada de consumo conversacional com IA (**Genie e Agente Python**) e fecha a última milha entregando resumos e alertas proativos (**n8n + Docker**).

### Perguntas de negócio que a plataforma responde

- Quais categorias de produto mais vendem, mais faturam e qual é o impacto do frete?
- Onde estão concentrados os atrasos de entrega e quais estados/regiões são mais afetados?
- Como o atraso na entrega impacta a nota e os temas dos comentários dos clientes?
- Qual é o ticket médio e como ele varia por região e forma de pagamento?
- Quais vendedores concentram o maior volume de pedidos e os maiores índices de problemas?

## Arquitetura da Plataforma

```mermaid
flowchart LR
    A["CSVs Olist (Kaggle)"] --> B["Cap. 1: ETL Python"]
    B --> C[("BigQuery (DW)")]
    C --> D["Dashboard Power BI"]

    A --> E["Cap. 2: Databricks Lakehouse<br/>(Bronze → Prata → Ouro)"]
    F[("Cap. 4: MongoDB<br/>(Avaliações NoSQL)")] --> E

    E --> G["Cap. 3: Agentes de IA<br/>(Genie + Agente Python)"]
    E --> H["Cap. 5: Automação n8n<br/>(Docker + API SQL + SMTP)"]
```

## Capítulos da Plataforma

| # | Capítulo | Papel na história | Principais entregas e resultados | Stack Tecnológica | Status |
|---|---------|-------------------|----------------------------------|-------------------|--------|
| 1 | [ETL e Data Warehouse](./01-BigQuery_ETL_DW) | **Ingestão e BI** | Limpeza em Python, carga no BigQuery, modelagem Estrela (Fato + Dimensões) e painel Power BI (R\$ 13,59 mi em vendas, 98.666 pedidos). | Python, Pandas, Google BigQuery, SQL, Power BI | ✅ Concluído |
| 2 | [Lakehouse em Camadas](./02-Databricks_Lakehouse) | **Qualidade e Escala** | Arquitetura Medalhão (Bronze, Prata e Ouro) com `MERGE` incremental idempotente e suíte automatizada de 26 testes de qualidade. | Databricks, PySpark, Spark SQL, Delta Lake, Unity Catalog | ✅ Concluído |
| 3 | [Agentes de Dados com IA](./03-Databricks_AI_Agent) | **Consumo Conversacional** | Camada semântica em português, Espaço Genie (**8/8 acertos**) e Agente Python com validação de segurança SQL e auto-correção (6/8 na primeira rodada e **8/8** após refinar as regras de negócio). | Databricks Genie, Foundation Model APIs, Python, SQL | ✅ Concluído |
| 4 | [Avaliações no MongoDB](./04-MongoDB_Reviews) | **Dados Semiestruturados** | Carga de 99.224 avaliações com chave composta, classificação temática por palavras-chave (`$regex`), análises com Aggregation Pipelines e integração ao Lakehouse. | MongoDB, Docker, PyMongo, PySpark, Databricks | ✅ Concluído |
| 5 | [Automação com n8n](./05-N8N_Automation) | **Última Milha e Alertas** | Fluxo agendado em Docker que consulta KPIs na camada Ouro via API REST e dispara alertas por e-mail quando o atraso supera 5% (6,59% detectado). | n8n, Docker, Docker Compose, Databricks SQL API, JavaScript, SMTP | ✅ Concluído |

## Números Consolidados do Ecossistema

- **Volume de negócio processado:** 98.666 pedidos únicos, 112.650 itens vendidos e **R\$ 13.591.643,70** em faturamento bruto (excluindo frete).
- **Confiabilidade e Qualidade:** 26 regras automatizadas de validação de chaves, nulos, valores e integridade referencial no Lakehouse, além de 99.224 avaliações carregadas no MongoDB e classificadas por tema.
- **Precisão e Segurança em IA:** Databricks Genie com 8/8 acertos nos benchmarks e Agente Python com 6/8 na primeira rodada e 8/8 após refinar as regras de negócio, além de 3/3 pedidos perigosos tratados com segurança (comandos destrutivos como `DROP` e `UPDATE` e leitura fora da camada Ouro).
- **Monitoramento Ativo:** Taxa de atraso logístico de **6,59%** (por item entregue), acima do limite de 5% adotado como exemplo, monitorada por um fluxo agendado que envia alertas por e-mail enquanto o contêiner estiver ligado.

## Dificuldades Superadas e Lições de Engenharia

Construir uma plataforma integrada exigiu lidar com problemas reais de dados e infraestrutura além do código feliz:

1. **Inflação de valores por granularidade (`Cap. 1`):** Ao cruzar pagamentos diretamente com os itens, o valor pago se repetia em cada item do pedido, e o total subia de R\$ 16,0 mi para R\$ 20,3 mi. *Solução:* agregar os pagamentos por `order_id` antes de qualquer junção com a tabela fato.
2. **Chaves falsas em dados semiestruturados (`Cap. 4`):** No dataset de avaliações, o campo `review_id` não é único (o mesmo `review_id` aparece ligado a pedidos diferentes). *Solução:* criar uma chave primária composta (`review_id` + `order_id`) antes da ingestão no MongoDB.
3. **Ambiguidade de negócio em agentes de IA (`Cap. 3`):** Na primeira avaliação, o agente em Python acertou 6 de 8 perguntas porque interpretou "estado que mais compra" como contagem de clientes únicos em vez de faturamento (`SUM(price)`). Além disso, a métrica inicial de segurança olhava apenas o status final (`ok`) após o laço de auto-correção. *Solução:* refinar as regras de negócio explícitas no prompt (levando o placar para **8/8**) e instrumentar o log para contabilizar recusas intermediárias e integridade das tabelas.
4. **Ambientes, regiões de nuvem e contêineres (`Cap. 1, 2, 4 e 5`):** Configurar regiões compatíveis no BigQuery, gerenciar permissões e tokens (`PAT`), estruturar volumes persistentes no Docker para MongoDB e n8n e isolar segredos no `.gitignore` mostraram na prática que engenharia de ambiente é parte central do trabalho.

## Fonte de dados

**Brazilian E-Commerce Public Dataset by Olist**, disponibilizado publicamente no Kaggle. Reúne pedidos reais realizados em um marketplace brasileiro entre setembro de 2016 e outubro de 2018, divididos em 9 arquivos relacionais:

| Arquivo | Conteúdo |
|---------|----------|
| `olist_orders_dataset` | Pedidos, status e marcos temporais de aprovação e entrega |
| `olist_order_items_dataset` | Itens de cada pedido, preço, frete e identificador do vendedor |
| `olist_order_payments_dataset` | Formas de pagamento, parcelas e valores transacionados |
| `olist_order_reviews_dataset` | Notas de 1 a 5 e comentários em texto livre dos clientes |
| `olist_customers_dataset` | Clientes únicos e localização geográfica |
| `olist_sellers_dataset` | Vendedores parceiros e localização |
| `olist_products_dataset` | Catálogo de produtos, categorias e dimensões físicas |
| `olist_geolocation_dataset` | Prefixos de CEP com coordenadas de latitude e longitude |
| `product_category_name_translation` | Tradução dos nomes de categoria para o inglês |

*Os dados pertencem à Olist. Consulte os termos de licença na página oficial do dataset no Kaggle. Os arquivos CSV brutos não são versionados neste repositório devido ao tamanho.*

## Estrutura do repositório

```text
Olist_Data_Platform/
├── 01-BigQuery_ETL_DW/          # Ingestão Python, modelagem DW no BigQuery e painel Power BI
├── 02-Databricks_Lakehouse/     # Arquitetura Medalhão (Bronze/Prata/Ouro) e testes de qualidade
├── 03-Databricks_AI_Agent/      # Camada semântica, Databricks Genie e Agente SQL em Python
├── 04-MongoDB_Reviews/          # Pipeline NoSQL com MongoDB, Docker e integração ao Lakehouse
├── 05-N8N_Automation/           # Orquestração de resumos e alertas via API REST, Docker e SMTP
├── Docs/                        # Reservada para materiais gerais (os prints ficam na pasta Docs/ ou Dashboard/ de cada capítulo)
├── .gitignore                   # Proteção contra versionamento de dados brutos e credenciais
└── README.md                    # Visão geral e arquitetura do ecossistema
```

## Como reproduzir

1. **Clone o repositório:**
   ```bash
   git clone https://github.com/SthefanyCAF/Olist_Data_Platform.git
   ```
2. **Prepare os dados brutos:** Baixe os 9 arquivos CSV no Kaggle e salve-os em `01-BigQuery_ETL_DW/Data/Raw/`. Para o capítulo 4, copie também o `olist_order_reviews_dataset.csv` para `04-MongoDB_Reviews/Data/Raw/`.
3. **Configure credenciais locais:** Crie uma pasta `credentials/` na raiz (já ignorada pelo `.gitignore`) para armazenar chaves de serviço do Google Cloud e mantenha tokens do Databricks e senhas SMTP apenas nas variáveis/cofres locais de cada ferramenta.
4. **Execute capítulo por capítulo:** Siga as instruções detalhadas no `README.md` interno de cada pasta, respeitando a ordem sequencial (`01` → `02` → `03` / `04` → `05`), pois cada etapa consome os artefatos gerados pela anterior.

## Autora

Feito por **Sthéfany Ferreira** — Graduanda em Engenharia de Software com foco em Engenharia e Análise de Dados.

- **LinkedIn:** [linkedin.com/in/sthefanycaf](https://www.linkedin.com/in/sthefanycaf/)
- **GitHub:** [github.com/SthefanyCAF](https://github.com/SthefanyCAF)