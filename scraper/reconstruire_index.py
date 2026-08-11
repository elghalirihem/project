import json
import chromadb
from sentence_transformers import SentenceTransformer

print("Chargement du modèle d'embeddings...")
embed_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

with open("astree_chunks.json", "r", encoding="utf-8") as f:
    chunks = json.load(f)

print(f"{len(chunks)} chunks à indexer.")

client_chroma = chromadb.PersistentClient(path="./chroma_db")

# Supprime l'ancienne collection si elle existe
try:
    client_chroma.delete_collection("astree")
    print("Ancienne collection supprimée.")
except Exception as e:
    print(f"Pas d'ancienne collection à supprimer ({e}).")

# Recrée la collection avec la métrique cosinus
collection = client_chroma.create_collection(
    name="astree",
    metadata={"hnsw:space": "cosine"}
)

textes = [c["texte"] for c in chunks]
metadatas = [{"titre": c["titre"], "url": c["url"]} for c in chunks]
ids = [f"chunk_{i}" for i in range(len(chunks))]

print("Calcul des embeddings...")
embeddings = embed_model.encode(textes, show_progress_bar=True).tolist()

print("Insertion dans ChromaDB...")
collection.add(
    ids=ids,
    embeddings=embeddings,
    documents=textes,
    metadatas=metadatas
)

print(f"\nTerminé. Nombre de documents dans la collection : {collection.count()}")
print(f"Métadonnées de la collection : {collection.metadata}")