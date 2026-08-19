import json
import chromadb
from sentence_transformers import SentenceTransformer


def categoriser_chunk(chunk):
    """Déduit une catégorie stable à partir du titre et de l'URL du site."""
    texte = " ".join((chunk.get("titre", ""), chunk.get("url", ""))).lower()
    mots_categories = {
        "automobile": ("automobile", "auto", "voiture"),
        "habitation": ("habitation", "logement", "maison"),
        "voyage": ("voyage", "assistance voyage"),
        "bateau": ("bateau", "plaisance", "naval"),
        "prevoyance": ("prévoyance", "prevoyance", "accident"),
        "epargne": ("épargne", "epargne", "retraite"),
        "garantie_pret": ("prêt", "pret", "crédit", "credit"),
        "sinistre": ("sinistre",),
        "contact": ("contact", "agence"),
    }
    for categorie, mots in mots_categories.items():
        if any(mot in texte for mot in mots):
            return categorie
    return "general"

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
metadatas = [
    {
        "titre": chunk["titre"],
        "url": chunk["url"],
        "categorie": categoriser_chunk(chunk),
    }
    for chunk in chunks
]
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
