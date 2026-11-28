from pymongo import MongoClient

# Palavras-chave (trechos) de cada tema. Busca sem diferenciar maiúsculas de minúsculas.
TEMAS = {
    "entrega": ["entreg", "prazo", "atras", "demor", "chegou", "chegar", "correio",
                "transportadora", "frete", "rastre"],
    "produto": ["qualidade", "defeito", "quebrad", "quebrou", "danific", "falsific",
                "original", "funcion", "diferente", "tamanho",
                "falt", "incomplet", "durabil", "durou", "dure", "usado"],
    "atendimento": ["atendimento", "vendedor", "contato", "respost", "respond",
                    "cancel", "reembols", "estorn", "devolu", "troca", "suporte"],
    "preco": ["barato", "preço", "preco", "valor", "custo", "caro", "promo"],
    "loja": ["loja", "lannister", "site", "confiáv", "confiav", "segur"],
}

client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
reviews = client["olist"]["reviews"]

# Recomeça do zero: rodar o script de novo não acumula temas repetidos.
reviews.update_many({}, {"$unset": {"temas": ""}})

for tema, trechos in TEMAS.items():
    padrao = "|".join(trechos)
    resultado = reviews.update_many(
        {"comment_message": {"$regex": padrao, "$options": "i"}},
        {"$addToSet": {"temas": tema}},
    )
    print(f"{tema}: {resultado.modified_count} comentários")

# Comentário que não bateu em nenhum tema vira "outros".
resultado = reviews.update_many(
    {"comment_message": {"$exists": True}, "temas": {"$exists": False}},
    {"$set": {"temas": ["outros"]}},
)
print(f"outros: {resultado.modified_count} comentários")

print("Comentários com tema:", reviews.count_documents({"temas": {"$exists": True}}))
print("Comentários no total:", reviews.count_documents({"comment_message": {"$exists": True}}))