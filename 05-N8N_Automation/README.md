# Projeto 5: Automação de Resumos e Alertas com n8n e Docker

Quinto e último capítulo da [Olist Data Platform](../README.md). Os capítulos anteriores construíram a ingestão, o Lakehouse no Databricks, os agentes de IA e a integração NoSQL com MongoDB. Aqui, o objetivo é **fechar a última milha dos dados**: levar indicadores executivos e alertas operacionais até quem toma decisão, de forma automática e sem depender de consultas manuais.

Para isso, foi configurado um ambiente **n8n self-hosted via Docker** que consulta diretamente a camada ouro do Databricks pela **SQL Statement Execution API**, aplica regras de negócio em JavaScript e dispara e-mails condicionais.

## Objetivo

Automatizar o monitoramento semanal de faturamento, pedidos, ticket médio e atrasos na entrega, enviando um **resumo executivo por e-mail** e disparando um **alerta crítico** sempre que a taxa de atraso ultrapassar o limite operacional de **5%**.

## Arquitetura

```mermaid
flowchart LR
    A["Gatilho: Agendamento Semanal (Seg 8h) ou Manual"] --> B["HTTP Request: Databricks SQL API"]
    B --> C["Camada Ouro: workspace.olist_gold.fact_order_items"]
    C --> D["Code (JS): Formatação de KPIs e Regra de Alerta"]
    D --> E{"IF: Atraso > 5%?"}
    E -- "Sim (true)" --> F["Send Email: Alerta Crítico"]
    E -- "Não (false)" --> G["Send Email: Resumo Normal"]
```

## Estrutura de arquivos

| Arquivo / Pasta | O que faz |
|---|---|
| `docker-compose.yml` | Sobe o contêiner `n8n-olist` com fuso horário `America/Sao_Paulo` e volume persistente `n8n_data` |
| `Workflows/workflow_olist_resumo.json` | Definição completa do fluxo exportado do n8n (gatilhos, consulta SQL, lógica JS, decisão e envio SMTP) |
| `Docs/` | Capturas de tela do ambiente Docker ativo, do fluxo completo no n8n e do e-mail de alerta recebido |

## Como cada parte funciona

### 1. Infraestrutura com Docker (`docker-compose.yml`)

Em vez de depender de planos de avaliação temporários na nuvem, o n8n foi implantado localmente na edição **Community self-hosted** via Docker Compose:

- **Persistência de dados:** O volume `n8n_data` garante que o fluxo, o histórico de execuções e as credenciais criptografadas não se percam ao reiniciar o contêiner.
- **Fuso horário configurado:** As variáveis `GENERIC_TIMEZONE` e `TZ` foram definidas como `America/Sao_Paulo` para que o agendador dispare exatamente às 8h no horário de Brasília.

![Contêiner n8n ativo via Docker Compose](./Docs/n8n_docker_up.png)

### 2. Consulta direta à Camada Ouro via API REST

O nó **Consultar KPIs (Databricks Gold)** faz uma requisição `POST` autenticada por token (`Personal Access Token` armazenado nas credenciais internas do n8n) para o endpoint `/api/2.0/sql/statements` do SQL Warehouse, executando uma agregação única sobre `fact_order_items`:

```sql
SELECT
  COUNT(DISTINCT order_id) AS total_pedidos,
  COUNT(*) AS total_itens,
  ROUND(SUM(price), 2) AS faturamento,
  ROUND(SUM(price) / COUNT(DISTINCT order_id), 2) AS ticket_medio,
  ROUND(
    100.0 * SUM(CASE WHEN is_late THEN 1 ELSE 0 END) /
    NULLIF(SUM(CASE WHEN delivered_date IS NOT NULL THEN 1 ELSE 0 END), 0),
    2
  ) AS pct_atraso
FROM workspace.olist_gold.fact_order_items
```

### 3. Tratamento de dados, decisão e envio de e-mail

- **Formatação e regra de negócio (`Code` em JavaScript):** Extrai os valores do `data_array` retornado pela API, formata moedas (`BRL`) e milhares no padrão brasileiro e avalia a bandeira booleana `pctAtraso > 5.0`.
- **Roteamento condicional (`IF`):**
  - Se `alertaAtraso` for verdadeiro (`true`), o fluxo segue pelo ramo superior e dispara um e-mail com assunto de **Alerta Crítico**.
  - Caso contrário (`false`), segue pelo ramo inferior e envia o **Resumo Semanal** padrão.

![Fluxo completo executado no n8n](./Docs/n8n_fluxo.png)

## Resultados

Nos testes executados sobre a base consolidada da Olist:

- **Faturamento Total:** R$ 13.591.643,70
- **Pedidos Únicos:** 98.666
- **Itens Vendidos:** 112.650
- **Ticket Médio:** R$ 137,75
- **Taxa de Atraso Logístico:** **6,59%** (acima do teto de 5%, acionando automaticamente o ramo de alerta crítico e entregando o relatório na caixa de entrada via SMTP).

![E-mail de alerta crítico recebido](./Docs/n8n_email_alerta.png)

## Segurança e limitações

- **Segredos isolados do repositório:** O token do Databricks (`Databricks PAT`) e a senha de aplicativo SMTP do Gmail ficam armazenados exclusivamente no volume interno do n8n (`n8n_data`), sem nenhuma credencial exposta no `docker-compose.yml` ou no arquivo JSON do workflow.
- **Execução local vs. nuvem:** Como o ambiente roda em Docker local para manter custo zero e reprodutibilidade no portfólio, o agendamento semanal depende de a máquina e o contêiner estarem ligados no horário programado. Em um cenário corporativo de produção, o mesmo `docker-compose.yml` seria implantado em uma VM dedicada na nuvem (como AWS EC2 ou Google Compute Engine).

## O que aprendi

- **Dados só geram valor quando chegam a quem decide:** Construir tabelas ouro e modelos bem avaliados é metade do caminho; automatizar a entrega proativa reduz a dependência de acesso manual aos painéis.
- **Integração via API REST desacopla ferramentas:** Usar a SQL Statement Execution API permitiu conectar o n8n ao Databricks de forma leve, sem precisar instalar drivers ODBC ou conectores pesados.
- **Reprodutibilidade com Docker:** Empacotar a ferramenta de automação em um arquivo `docker-compose.yml` simples torna o projeto fácil de subir, testar e demonstrar em qualquer ambiente.

## Como reproduzir

1. Tenha a camada ouro (`workspace.olist_gold.fact_order_items`) criada no [Projeto 2](../02-Databricks_Lakehouse) e um SQL Warehouse ativo no Databricks.
2. Na pasta `05-N8N_Automation`, suba o ambiente com:
   ```bash
   docker compose up -d
   ```
3. Acesse `http://localhost:5678`, crie sua conta local e importe o arquivo `Workflows/workflow_olist_resumo.json`.
4. Cadastre duas credenciais no n8n:
   - **Header Auth** (`Databricks PAT`): `Name = Authorization` e `Value = Bearer <SEU_TOKEN_DATABRICKS>`.
   - **SMTP** (`SMTP account`): servidor SMTP (ex: `smtp.gmail.com`, porta `465`, SSL/TLS ativo) com sua senha de aplicativo.
5. No nó **Consultar KPIs (Databricks Gold)**, troque `SEU-WORKSPACE.cloud.databricks.com` pela URL do seu workspace e ajuste o `warehouse_id` (ID do seu SQL Warehouse, em *SQL Warehouses > Connection details*); depois preencha os e-mails de origem/destino e clique em **Execute workflow** para testar.
6. Para ligar o agendamento semanal, clique em **Publish**: o fluxo é importado inativo.

## Tecnologias

n8n (Self-Hosted Community), Docker, Docker Compose, Databricks SQL Statement Execution API, JavaScript, SQL e SMTP.

## Fonte de dados

Brazilian E-Commerce Public Dataset by Olist, disponível no Kaggle. Os dados pertencem à Olist; consulte a licença na página do dataset.

## Autora

Feito por **Sthéfany Ferreira**, em transição para Engenharia de Dados.

- LinkedIn: https://www.linkedin.com/in/sthefanycaf/
- GitHub: https://github.com/SthefanyCAF