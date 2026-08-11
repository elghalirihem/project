import json
import chromadb

# 1. Vérifier dans astree_chunks.json
with open("astree_chunks.json", "r", encoding="utf-8") as f:
    chunks = json.load(f)

print(f"Nombre total de chunks dans astree_chunks.json : {len(chunks)}")

pages_cibles = ["Présentation", "Gouvernance"]
for page in pages_cibles:
    trouves = [c for c in chunks if page.lower() in json.dumps(c, ensure_ascii=False).lower()]
    print(f"\nChunks contenant '{page}' dans astree_chunks.json : {len(trouves)}")
    for c in trouves[:2]:
        print(f"  - {str(c)[:150]}...")

# 2. Vérifier dans ChromaDB directement
client_chroma = chromadb.PersistentClient(path="./chroma_db")
collection = client_chroma.get_collection("astree")
total = collection.count()
print(f"\nNombre total de documents dans ChromaDB : {total}")

tous = collection.get(include=["metadatas"])
titres_chroma = set(m.get("titre", "?") for m in tous["metadatas"])
print(f"\nTitres de pages présents dans ChromaDB ({len(titres_chroma)}) :")
for t in sorted(titres_chroma):
    print(f"  - {t}")