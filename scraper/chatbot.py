import os
import chromadb
from sentence_transformers import SentenceTransformer
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# ── Config ──
GROQ_MODEL = "llama-3.3-70b-versatile"
TOP_K = 5  # nombre de passages récupérés

# ── Chargement des composants (une seule fois au démarrage) ──
print("Chargement du modèle d'embeddings...")
embed_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

client_chroma = chromadb.PersistentClient(path="./chroma_db")
collection = client_chroma.get_collection("astree")

client_groq = Groq(api_key=os.environ.get("GROQ_API_KEY"))

SYSTEM_PROMPT = """Tu es l'assistant intelligent officiel d'ASTREE Assurances.

Règles :
1. Réponds uniquement à partir des passages de contexte fournis, provenant du site officiel ASTREE Assurances.
2. Ne dis jamais que tu es un modèle Groq, Llama, ou autre. Tu es "l'assistant ASTREE".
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

    completion = client_groq.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=100
    )
    return completion.choices[0].message.content.strip()
def rechercher_passages(question, top_k=TOP_K):
    vecteur_question = embed_model.encode(question).tolist()
    resultats = collection.query(
        query_embeddings=[vecteur_question],
        n_results=top_k
    )
    passages = []
    for doc, meta in zip(resultats["documents"][0], resultats["metadatas"][0]):
        passages.append({"texte": doc, "source": meta.get("titre", ""), "url": meta.get("url", "")})
    return passages

def construire_contexte(passages):
    blocs = []
    for i, p in enumerate(passages, 1):
        blocs.append(f"[Passage {i} - Source: {p['source']}]\n{p['texte']}")
    return "\n\n".join(blocs)

def preparer_requete(question, historique=None):
    if historique:
        messages_user = [m["content"] for m in historique if m["role"] == "user"]
        premier_sujet = messages_user[0] if messages_user else ""
        requete_recherche = f"{premier_sujet} {question}"
    else:
        requete_recherche = question
    passages = rechercher_passages(requete_recherche)
    contexte = construire_contexte(passages)

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    if historique:
        messages.extend(historique[-10:])

    messages.append({
        "role": "user",
        "content": f"Contexte:\n{contexte}\n\nQuestion: {question}"
    })

    sources = list(set(p["url"] for p in passages))
    return messages, sources


def generer_reponse(question, historique=None):
    messages, sources = preparer_requete(question, historique)

    completion = client_groq.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.3,
        max_tokens=500
    )

    reponse = completion.choices[0].message.content
    return {"reponse": reponse, "sources": sources}


def generer_reponse_stream(messages):
    stream = client_groq.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.3,
        max_tokens=500,
        stream=True
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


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