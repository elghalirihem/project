import chromadb
from sentence_transformers import SentenceTransformer

print("Chargement du modèle d'embeddings...")
embed_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

client_chroma = chromadb.PersistentClient(path="./chroma_db")
collection = client_chroma.get_collection("astree")

questions_test = [
    "ASTREE propose-t-elle un simulateur en ligne pour l'assurance auto ?",
    "ASTREE est-elle cotée en bourse ?",
    "Que couvre la Prévoyance ASTREE ?",
    "Quel groupe possède ASTREE Assurances ?",
]

for question in questions_test:
    print("\n" + "=" * 80)
    print(f"QUESTION : {question}")
    print("=" * 80)

    vecteur = embed_model.encode(question).tolist()
    resultats = collection.query(
        query_embeddings=[vecteur],
        n_results=8,
        include=["documents", "metadatas", "distances"]
    )

    for i, (doc, meta, dist) in enumerate(
        zip(resultats["documents"][0], resultats["metadatas"][0], resultats["distances"][0]), 1
    ):
        print(f"\n[{i}] distance={dist:.4f} | source={meta.get('titre', '')}")
        print(f"    {doc[:200]}...")