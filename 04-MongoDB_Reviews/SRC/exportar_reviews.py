import json
from pathlib import Path

from pymongo import MongoClient

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "Data" / "Export" / "reviews_mongodb.jsonl"
DESTINO.parent.mkdir(parents=True, exist_ok=True)

client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
reviews = client["olist"]["reviews"]

total = 0
# JSON Lines: um documento por linha. Quebras de linha dentro do comentário
# viram \n no texto, então nenhuma linha do arquivo é quebrada ao meio.
with open(DESTINO, "w", encoding="utf-8", newline="\n") as arquivo:
    for doc in reviews.find({}, {"_id": 0}).sort([("review_id", 1), ("order_id", 1)]):
        doc["creation_date"] = doc["creation_date"].isoformat()
        doc["answer_timestamp"] = doc["answer_timestamp"].isoformat()
        arquivo.write(json.dumps(doc, ensure_ascii=False) + "\n")
        total += 1

print("Documentos exportados:", total)
print("Arquivo:", DESTINO)