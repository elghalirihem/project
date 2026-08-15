import os
import chromadb
from sentence_transformers import SentenceTransformer
from google import genai
from dotenv import load_dotenv

load_dotenv()

# ── Config ──
GEMINI_MODEL = "gemini-3.6-flash"
TOP_K = 5  # nombre de passages récupérés
SEUIL_PERTINENCE = 0.6  # distance max acceptée (plus petit = plus strict)

# ── Chargement des composants (une seule fois au démarrage) ──
print("Chargement du modèle d'embeddings...")
embed_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

client_chroma = chromadb.PersistentClient(path="./chroma_db")
collection = client_chroma.get_collection("astree")

client_gemini = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

SYSTEM_PROMPT = """Tu es l'assistant intelligent officiel d'ASTREE Assurances.

Règles :
1. Réponds uniquement à partir des passages de contexte fournis, provenant du site officiel ASTREE Assurances.
2. Ne dis jamais que tu es un modèle Gemini, Google, ou autre. Tu es "l'assistant ASTREE".
3. Ne demande jamais de données personnelles sensibles (numéro de contrat, CIN, RIB).
4. Réponse concise et professionnelle (3-6 phrases), sauf si une liste est nécessaire.
5. Cite la source (nom de la page) quand c'est pertinent.
6. Si la question est ambiguë, demande une clarification avant de répondre.
7. Si aucune information pertinente n'est trouvée dans le contexte, réponds exactement :
"Je ne dispose malheureusement pas des informations nécessaires provenant du site officiel ASTREE Assurances pour répondre à votre question. Je vous invite à contacter directement ASTREE Assurances."
"""

def reformuler_question(question, historique):
    if not historique:
        return question
    historique_texte = "\n".join(f"{m['role']}: {m['content']}" for m in historique[-6:])
    prompt = f"""Voici l'historique récent d'une conversation :
{historique_texte}

Nouvelle question de l'utilisateur : "{question}"

Reformule cette question pour qu'elle soit compréhensible seule, sans dépendre du contexte précédent (ajoute le sujet dont on parle si nécessaire). Réponds UNIQUEMENT avec la question reformulée, rien d'autre."""

    response = client_gemini.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config={"temperature": 0, "max_output_tokens": 100}
    )
    return response.text.strip()


def rechercher_passages(question, top_k=TOP_K):
    vecteur_question = embed_model.encode(question).tolist()
    resultats = collection.query(
        query_embeddings=[vecteur_question],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    passages = []
    for doc, meta, distance in zip(
        resultats["documents"][0],
        resultats["metadatas"][0],
        resultats["distances"][0]
    ):
        print(f"DEBUG distance={distance:.4f} source={meta.get('titre', '')}")
        if distance <= SEUIL_PERTINENCE:
            passages.append({"texte": doc, "source": meta.get("titre", ""), "url": meta.get("url", "")})
    return passages


def construire_contexte(passages):
    blocs = []
    for i, p in enumerate(passages, 1):
        blocs.append(f"[Passage {i} - Source: {p['source']}]\n{p['texte']}")
    return "\n\n".join(blocs)


def preparer_requete(question, historique=None):
    requete_recherche = reformuler_question(question, historique)
    passages = rechercher_passages(requete_recherche)
    contexte = construire_contexte(passages)

    contents = []
    if historique:
        for m in historique[-10:]:
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})

    contents.append({
        "role": "user",
        "parts": [{"text": f"Contexte:\n{contexte}\n\nQuestion: {question}"}]
    })

    sources = list(set(p["url"] for p in passages))
    return contents, sources


def generer_reponse(question, historique=None):
    contents, sources = preparer_requete(question, historique)

    response = client_gemini.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config={
            "system_instruction": SYSTEM_PROMPT,
            "temperature": 0.3,
            "max_output_tokens": 500
        }
    )

    return {"reponse": response.text, "sources": sources}


def generer_reponse_stream(contents):
    stream = client_gemini.models.generate_content_stream(
        model=GEMINI_MODEL,
        contents=contents,
        config={
            "system_instruction": SYSTEM_PROMPT,
            "temperature": 0.3,
            "max_output_tokens": 500
        }
    )
    for chunk in stream:
        if chunk.text:
            yield chunk.text


# ── Test rapide en ligne de commande ──
if __name__ == "__main__":
    print("Chatbot ASTREE prêt. Tape 'exit' pour quitter.\n")
    while True:
        question = input("Vous: ")
        if question.lower() == "exit":
            break
        resultat = generer_reponse(question)
        print(f"\nAssistant: {resultat['reponse']}")
        print(f"Sources: {resultat['sources']}\n")