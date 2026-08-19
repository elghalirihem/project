import json
import chromadb
from sentence_transformers import SentenceTransformer


def categoriser_chunk(chunk):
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

# ── 1. Charger les chunks ──
with open("astree_chunks.json", "r", encoding="utf-8") as f:
    chunks = json.load(f)

print(f"Chunks chargés : {len(chunks)}")

# ── 2. Charger le modèle d'embeddings (multilingue, marche bien en français) ──
print("Chargement du modèle (peut prendre 1-2 min la première fois, il se télécharge)...")
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
print("Modèle chargé !")

# ── 3. Créer la base ChromaDB locale (fichier sur disque, pas de serveur à lancer) ──
client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection(name="astree")
print("Base ChromaDB prête !")

# ── 4. Vectoriser et indexer tous les chunks ──
textes = [c["texte"] for c in chunks]
ids = [f"chunk_{i}" for i in range(len(chunks))]
metadatas = [
    {
        "url": chunk["url"],
        "titre": chunk["titre"],
        "categorie": categoriser_chunk(chunk),
    }
    for chunk in chunks
]

print("Calcul des embeddings...")
embeddings = model.encode(textes, show_progress_bar=True).tolist()

# On vide la collection avant d'ajouter (évite les doublons si on relance le script)
existing = collection.get()
if existing["ids"]:
    collection.delete(ids=existing["ids"])

collection.add(
    documents=textes,
    embeddings=embeddings,
    metadatas=metadatas,
    ids=ids
)

print(f"\n{len(chunks)} chunks indexés dans ChromaDB !")

# ── 5. Test rapide de recherche ──
question_test = "Comment déclarer un sinistre auto ?"
vecteur_test = model.encode(question_test).tolist()
resultats = collection.query(query_embeddings=[vecteur_test], n_results=3)

print(f"\n--- Test de recherche pour : '{question_test}' ---")
for doc, meta in zip(resultats["documents"][0], resultats["metadatas"][0]):
    print(f"\n[Source: {meta['titre']}] ({meta['url']})")
    print(doc[:200] + "...")
