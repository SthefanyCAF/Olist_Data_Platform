from pathlib import Path
import pandas as pd
from pymongo import MongoClient

RAIZ = Path(__file__).resolve().parents[1]
CSV = RAIZ / "Data" / "Raw" / "olist_order_reviews_dataset.csv"
TAMANHO_LOTE = 10_000

df = pd.read_csv(
    CSV,
    parse_dates=["review_creation_date", "review_answer_timestamp"],
)
print("Linhas no CSV:", len(df))

# Uma avaliação é identificada por review_id + order_id.
duplicadas = df.duplicated(subset=["review_id", "order_id"]).sum()
print("Linhas repetidas (review_id + order_id):", duplicadas)
df = df.drop_duplicates(subset=["review_id", "order_id"])


def montar_documento(linha):
    doc = {
        "review_id": linha["review_id"],
        "order_id": linha["order_id"],
        "score": int(linha["review_score"]),
        "creation_date": linha["review_creation_date"].to_pydatetime(),
        "answer_timestamp": linha["review_answer_timestamp"].to_pydatetime(),
    }
    # Campo ausente não é gravado: no MongoDB, comentário vazio simplesmente não existe.
    if pd.notna(linha["review_comment_title"]):
        doc["comment_title"] = linha["review_comment_title"]
    if pd.notna(linha["review_comment_message"]):
        doc["comment_message"] = linha["review_comment_message"]
    return doc


documentos = [montar_documento(linha) for linha in df.to_dict("records")]

client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
colecao = client["olist"]["reviews"]

colecao.drop()  # recarga limpa: rodar o script duas vezes não duplica nada
for inicio in range(0, len(documentos), TAMANHO_LOTE):
    colecao.insert_many(documentos[inicio:inicio + TAMANHO_LOTE])
    print(f"Inseridos {min(inicio + TAMANHO_LOTE, len(documentos))} de {len(documentos)}")

colecao.create_index([("review_id", 1), ("order_id", 1)], unique=True)
colecao.create_index("order_id")

print("Documentos na coleção:", colecao.count_documents({}))
print("Com comment_message:", colecao.count_documents({"comment_message": {"$exists": True}}))
print("Com comment_title:", colecao.count_documents({"comment_title": {"$exists": True}}))
for nota in range(1, 6):
    print(f"Nota {nota}:", colecao.count_documents({"score": nota}))