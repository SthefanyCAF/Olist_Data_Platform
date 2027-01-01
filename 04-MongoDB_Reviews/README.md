# Projeto 4: Avaliações dos clientes com MongoDB

Quarto capítulo da [Olist Data Platform](../README.md). Os projetos 1 a 3 trabalharam com dados estruturados em tabelas. Aqui, a pergunta é: o que os clientes dizem nos comentários em texto, e isso tem relação com o atraso na entrega?

As avaliações entram na plataforma por um banco de documentos (**MongoDB**), os comentários são classificados por tema e o resultado segue para o Lakehouse do Databricks, onde é cruzado com os dados de entrega do projeto 2.

## Objetivo

Guardar as avaliações dos clientes (nota e comentário livre) em um banco NoSQL, descobrir sobre o que as pessoas reclamam e elogiam e **medir a relação entre os temas, as notas e o atraso na entrega**.

## Arquitetura

```mermaid
flowchart LR
    A["CSV de avaliações (Kaggle)"] --> B["Python: carga em lotes"]
    B --> C["MongoDB: olist.reviews"]
    C --> D["Consultas e agregações"]
    C --> E["Classificação por tema (palavras-chave)"]
    E --> C
    C --> F["Exportação em JSON Lines"]
    F --> G["Databricks: volume landing"]
    G --> H["Bronze: order_reviews_mongodb"]
    H --> I["Prata: order_reviews_mongodb"]
    I --> J["Ouro: fact_reviews e fact_review_themes"]
    K["Ouro do projeto 2: fact_order_items"] --> J
    J --> L["Análise: temas, notas e atraso"]
```

## Scripts e notebooks

| Arquivo | O que faz |
|---|---|
| `SRC/teste_conexao.py` | Testa a conexão com o MongoDB local |
| `SRC/carregar_reviews.py` | Lê o CSV e grava cada avaliação como um documento na coleção `reviews`, com índices |
| `SRC/classificar_temas.py` | Marca cada comentário com um ou mais temas, por palavras-chave |
| `SRC/exportar_reviews.py` | Exporta a coleção para um arquivo JSON Lines |
| `Notebooks/01_exploracao_reviews.ipynb` | Conhece o CSV: formato, nulos, notas e repetidos |
| `Notebooks/02_consultas_reviews.ipynb` | Agregações no MongoDB: notas, meses, tamanho dos comentários, palavras e temas |
| `Notebooks/03_order_reviews_mongodb.ipynb` | Camadas bronze, prata e ouro no Databricks e o cruzamento com o atraso |

## Como cada parte funciona

### Carga no MongoDB

Cada avaliação vira um documento na coleção `reviews` do banco `olist`. Campos sem valor (um comentário vazio, por exemplo) simplesmente **não são gravados**. A carga apaga a coleção e insere de novo em lotes de 10.000, então rodar o script duas vezes não duplica nada. Um índice único em `review_id` + `order_id` impede avaliações repetidas, e um índice em `order_id` prepara o cruzamento com os pedidos.

![Carga das avaliações no MongoDB](./Docs/mongodb_carga.png)

### Consultas e agregações

Pipelines de agregação (`$group`, `$match`, `$sort`, `$unwind`) respondem: distribuição das notas, quem comenta, nota média por mês e tamanho do comentário por nota. As palavras mais citadas foram contadas em Python, separando notas 1 e 2 das notas 5.

### Classificação por tema

Seis temas: `entrega`, `produto`, `atendimento`, `preco`, `loja` e `outros`. Cada tema tem uma lista de trechos de palavras, e o MongoDB grava os temas encontrados em cada documento com `$regex` e `$addToSet`. Um comentário pode ter mais de um tema. O que não bate em nenhum vira `outros`. A lista de palavras foi refinada depois de ler uma amostra de `outros` (a primeira versão deixava 42,7% dos comentários sem tema).

![Resumo dos comentários por tema](./Docs/mongodb_temas.png)

No MongoDB, `outros` tem 15.039 comentários. Na camada prata são 15.030, porque 9 comentários que só tinham espaços foram descartados na limpeza.

### Exportação e Lakehouse

O MongoDB exporta um arquivo **JSON Lines** (um documento por linha), que guarda o array de temas e não quebra com as quebras de linha dentro dos comentários, como um CSV quebraria. O arquivo vai para o volume `landing` do Databricks e passa por:

- **Bronze:** o dado como chegou, mais a data de ingestão e o arquivo de origem;
- **Prata:** tipos corretos, texto limpo, sem repetidos, com o tamanho do comentário;
- **Ouro:** `fact_reviews` (uma linha por avaliação, com os dados de entrega do pedido) e `fact_review_themes` (uma linha por avaliação e tema).

Os números da prata foram conferidos contra os do MongoDB (linhas, comentários, pares repetidos e notas):

![Conferência da camada prata no Databricks](./Docs/databricks_conferencia_prata.png)

## Decisões

- **Chave da avaliação:** `review_id` + `order_id`. O `review_id` sozinho não serve, porque aparece repetido (814 repetições), ligado a pedidos diferentes.
- **JSON Lines no lugar de CSV** para levar os dados ao Databricks.
- **Nomes próprios** (`order_reviews_mongodb`) nas camadas bronze e prata, para não sobrescrever as tabelas de avaliações do projeto 2.
- **Comentários só com espaços** (9) viram nulos na prata, e o tema só existe quando há comentário.
- **Resumo do pedido antes do join:** a tabela de itens tem uma linha por item, então os dados de entrega foram resumidos por pedido para a avaliação não se multiplicar.

## Resultados

### As avaliações

- **99.224 avaliações**, das quais **40.968 (41,3%) têm comentário**. Nota média geral: **4,09**.
- Notas: 1 (11,5%), 2 (3,2%), 3 (8,2%), 4 (19,3%) e 5 (57,8%).
- Quem dá nota baixa escreve mais: **76,5%** das notas 1 têm comentário, contra **35,9%** das notas 5, e o texto é, em média, o dobro do tamanho (100 contra 52 caracteres).

### Nota e atraso na entrega

| Grupo | Avaliações | Nota média |
|---|---|---|
| No prazo | 89.949 | 4,29 |
| Com atraso | 6.410 | 2,27 |
| Sem dado de entrega | 2.865 | 1,76 |

![Nota média por situação de entrega](./Docs/databricks_nota_por_atraso.png)

No projeto 2 o "no prazo" incluía tudo o que não estava atrasado: com essa definição o resultado aqui é **4,21 no prazo e 2,27 com atraso**, praticamente igual ao do projeto 2 (4,21 e 2,26). Separar o terceiro grupo mostra que as avaliações sem dado de entrega (759 sem pedido na tabela ouro e 2.106 com pedido, mas sem a marcação de atraso) têm a **pior nota**, e que misturá-las ao grupo "no prazo" esconde isso.

![Nota média com dois grupos, como no projeto 2](./Docs/databricks_nota_dois_grupos.png)

### Temas e atraso

Entre as avaliações de pedidos atrasados, a base é **6,7%**. Cada tema comparado com ela:

| Tema | Comentários | % de pedidos atrasados | Nota média |
|---|---|---|---|
| atendimento | 3.205 | 14,7% | 2,74 |
| entrega | 17.878 | 12,3% | 3,84 |
| loja | 4.267 | 12,3% | 3,57 |
| outros | 14.502 | 7,7% | 3,96 |
| preco | 1.372 | 5,5% | 3,71 |
| produto | 5.868 | 4,2% | 3,26 |

![Temas e atraso na entrega](./Docs/databricks_temas_atraso.png)

- `atendimento`, `entrega` e `loja` aparecem com muito mais atraso do que a base: quem comenta sobre eles está, com mais frequência, falando de um pedido atrasado.
- `produto` tem nota baixa (3,26), mas só 4,2% de atraso, abaixo da base. A insatisfação com o produto **não vem do atraso**.
- O tema `entrega` mistura queixas e elogios ("chegou antes do prazo"), por isso a nota média dele (3,84) é alta apesar do atraso.

### Atraso ao longo do tempo

Mês a mês, a nota média cai nos mesmos meses em que o atraso sobe: em **março de 2018** (18,0% de pedidos atrasados, nota 3,78), **abril de 2018** (13,1%, nota 3,98) e **dezembro de 2017** (11,5%, nota 4,01). Em julho de 2018, com 1,6% de atraso, a nota média foi 4,33.

![Nota e atraso por mês](./Docs/databricks_atraso_por_mes.png)

## Limitações

- A classificação por palavras-chave é aproximada: 15.030 comentários (36,7%) ficaram em `outros`, e não foi medida a precisão com uma amostra rotulada à mão.
- A relação entre atraso e nota é uma **associação**, não prova a causa.
- Só 41,3% das avaliações têm comentário, e esse grupo tende a ter notas mais baixas, então os temas não representam todos os clientes.
- 2.865 avaliações ficaram sem dado de entrega e não entram na análise de atraso.
- O MongoDB roda local, em Docker, e a carga no Databricks é completa a cada execução (sem incremental, ao contrário da carga do projeto 2).

## Insights do projeto

- **Quem está insatisfeito escreve mais.** 76,5% das notas 1 têm comentário, contra 35,9% das notas 5, e o texto é quase o dobro do tamanho. Olhar só a nota perde o motivo da insatisfação.
- **O pior grupo é o que menos aparece.** As avaliações sem dado de entrega têm nota média 1,76, abaixo até das de pedidos atrasados (2,27). Misturá-las ao grupo "no prazo" escondia isso.
- **Atraso não explica tudo.** Atendimento, entrega e loja aparecem muito mais em pedidos atrasados do que a base (6,7%), mas produto aparece menos (4,2%) e ainda assim tem nota baixa. São dois problemas diferentes, com responsáveis diferentes.
- **O atraso tem época.** Março de 2018 teve 18,0% de pedidos atrasados e a menor nota média entre os meses com volume (3,78). É uma associação, e não prova a causa.

## Desafios e como resolvi

**Contagens que não batiam**

- Ao explorar o CSV, o `review_id` aparecia repetido 814 vezes, e o `order_id`, 551. Eu imaginava que o `review_id` fosse a chave, mas a mesma avaliação pode estar ligada a pedidos diferentes. A chave passou a ser `review_id` + `order_id`.
- No Databricks a prata tinha 40.968 comentários e o MongoDB, 40.977. Eram 9 comentários só com espaços, que viraram nulos na limpeza. Passei a gravar o tema só quando há comentário e registrei a decisão.
- A nota média "no prazo" deu 4,29, e no projeto 2 era 4,21. Parecia erro, mas era definição: o projeto 2 contava como "no prazo" tudo o que não estava atrasado, inclusive as 2.865 avaliações sem dado de entrega. Separando os três grupos, as duas contas fecharam.

**Problemas de ambiente, não de lógica**

- O `pymongo` funcionava no terminal e dava `ModuleNotFoundError` no notebook. Eram dois Pythons diferentes (3.12 e 3.14). Descobri imprimindo `sys.executable` e instalei a biblioteca com `%pip install` dentro do notebook.
- Rodar no VS Code um notebook feito para o Databricks dá erro de `pyspark`: código que usa `spark` e volumes só roda dentro do workspace.
- O arquivo exportado estava em uma pasta do workspace, mas o Spark lê do volume `landing`, então precisei copiá-lo para lá.

**Proteger o que já existia.** O projeto 2 já tinha tabelas chamadas `order_reviews`. Em vez de sobrescrevê-las, usei `order_reviews_mongodb` e conferi com `DESCRIBE HISTORY` que as originais continuavam como estavam.

**Palavras-chave.** A primeira lista deixou 42,7% dos comentários em `outros`. Li uma amostra, acrescentei palavras e criei os temas `preco` e `loja`, e o `outros` caiu para 36,7%. Uma das palavras mais citadas, `lannister`, não era reclamação: era o nome de uma loja, trocado na anonimização da base.

**Ficar perdida procurando o erro.** Em vários momentos passei bastante tempo sem saber o que estava errado. Quase sempre a causa estava no ambiente (Python diferente, caminho, código na célula errada) e não na lógica. O que ajudou foi ler a mensagem de erro até o fim, conferir o ambiente antes do código e comparar cada etapa com um número esperado.

## O que aprendi

**Sobre bancos NoSQL.** Eu não gostava muito de bancos NoSQL antes deste projeto. Agora entendo a importância deles, porque o comentário de um cliente é um dado que não cabe bem em uma tabela:

- **Estrutura flexível:** quando não há comentário, o campo simplesmente não existe no documento, sem coluna cheia de nulos.
- **Listas dentro do documento:** os temas de um comentário ficam em um array no próprio documento, sem uma tabela extra para ligar avaliação e tema.
- **Consultar e enriquecer o texto no próprio banco:** agregações, `$regex` e `$addToSet` classificaram os comentários sem tirá-los do MongoDB.
- **Cada ferramenta com o seu papel:** o MongoDB recebe e enriquece o dado semiestruturado, e o Lakehouse o analisa junto com os dados de pedidos. Os dois se complementam.

**Sobre engenharia de dados**

- **Chave composta e índice único** garantem no banco que não haja avaliação repetida.
- **Carga que pode rodar de novo:** apagar a coleção e recarregar evita duplicidade.
- **JSON Lines no lugar de CSV** quando o texto tem quebras de linha e listas.
- **Granularidade:** resumir os itens por pedido antes do join evita multiplicar as avaliações.
- **Definição de métrica:** a mesma "nota no prazo" dá números diferentes conforme a definição, então ela precisa ser escrita.
- **Conferir os números entre sistemas** (MongoDB e Databricks) funciona como teste de qualidade e foi o que mostrou os 9 comentários só com espaços.
- **Associação não é causa:** a nota cai nos meses de mais atraso, mas isso não prova que o atraso foi o motivo.
- **Coisas novas na prática:** pipelines de agregação (`$group`, `$unwind`, `$dateToString`), `update_many` com `$regex`, `DESCRIBE HISTORY` e volumes do Unity Catalog.

## Como reproduzir

1. Tenha o projeto 2 pronto (camada ouro com `fact_order_items`) e um MongoDB na porta 27017. Com Docker:
   ```bash
   docker run -d --name mongo-olist -p 27017:27017 -v mongo_data:/data/db mongo
   ```
2. Instale as bibliotecas: `python -m pip install pymongo pandas`.
3. Baixe o CSV de avaliações do Kaggle e coloque em `Data/Raw` (a pasta `Data/` não vai para o GitHub).
4. Rode, na ordem: `SRC/carregar_reviews.py`, `SRC/classificar_temas.py` e `SRC/exportar_reviews.py`.
5. Envie `Data/Export/reviews_mongodb.jsonl` ao volume `landing` do Databricks (`workspace.olist_raw.landing`).
6. Importe e rode, no Databricks, o notebook `03_order_reviews_mongodb`.

## Próximos passos

- [Projeto 5](../05-N8N_Automation): automações que levam resumos e alertas a quem decide.

## Tecnologias

MongoDB, PyMongo, Python, pandas, Databricks, PySpark, Spark SQL, Unity Catalog, Git e GitHub.

## Fonte de dados

Brazilian E-Commerce Public Dataset by Olist, disponível no Kaggle. Os dados pertencem à Olist; consulte a licença na página do dataset. Os nomes de lojas e parceiros nos comentários aparecem substituídos por nomes de casas de *Game of Thrones*, conforme a anonimização da própria base.

## Autora

Feito por **Sthéfany Ferreira**.

- LinkedIn: [linkedin.com/in/sthefanycaf](https://www.linkedin.com/in/sthefanycaf/)
- GitHub: [github.com/SthefanyCAF](https://github.com/SthefanyCAF)
