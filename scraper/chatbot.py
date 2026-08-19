import os
import re
import time
import hashlib
import json
from collections import defaultdict

import numpy as np
import chromadb
import requests

from sentence_transformers import SentenceTransformer, CrossEncoder
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv()

# Le service doit pouvoir démarrer avec les modèles déjà téléchargés, même si
# la machine n'a pas accès à Hugging Face. Mettre MODEL_LOCAL_FILES_ONLY=false
# dans .env autorise explicitement un premier téléchargement des modèles.
MODEL_LOCAL_FILES_ONLY = os.getenv("MODEL_LOCAL_FILES_ONLY", "true").lower() != "false"
if MODEL_LOCAL_FILES_ONLY:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")

# Modèle Ollama principal
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral:7b-instruct-q4_0")

# Modèle utilisé pour les tâches rapides
# On utilise ici le même modèle pour simplifier.
OLLAMA_MODEL_FAST = os.getenv("OLLAMA_MODEL_FAST", OLLAMA_MODEL)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

TOP_K_INITIAL = 40
TOP_K_FINAL = 5

# Une similarité cosinus minimale évite d'envoyer au LLM des passages qui ne
# sont présents que parce qu'ils figurent dans le Top-K vectoriel.
SEUIL_SIMILARITE_COSINUS = 0.20

LAMBDA_DIVERSITE = 0.6
RRF_K = 60


# ============================================================
# CHARGEMENT DES MODELES
# ============================================================

print("Chargement du modèle d'embeddings...")

embed_model = SentenceTransformer(
    "paraphrase-multilingual-MiniLM-L12-v2",
    local_files_only=MODEL_LOCAL_FILES_ONLY,
)

EMBED_DIM = 384


print("Chargement du reranker cross-encoder...")

reranker = CrossEncoder(
    # Le reranker précédent (ms-marco-MiniLM-L-6-v2) est entraîné en anglais.
    # mMARCO accepte notamment l'arabe, le français et l'anglais.
    os.getenv(
        "RERANKER_MODEL",
        "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    ),
    local_files_only=MODEL_LOCAL_FILES_ONLY,
)


print("Connexion à ChromaDB...")

client_chroma = chromadb.PersistentClient(
    path="./chroma_db"
)

collection = client_chroma.get_collection(
    "astree"
)


# ============================================================
# VERIFICATION OLLAMA
# ============================================================

print("Vérification du modèle Ollama...")

try:
    response = requests.post(
        f"{OLLAMA_URL}/api/show",
        json={"name": OLLAMA_MODEL},
        timeout=10,
    )
    response.raise_for_status()
    print(f"Modèle Ollama disponible : {OLLAMA_MODEL}")
except Exception as e:
    print(f"Le modèle Ollama '{OLLAMA_MODEL}' n'est pas disponible.")
    print("Lance cette commande :")
    print(f"    ollama pull {OLLAMA_MODEL}")
    print(f"Erreur : {e}")


# ============================================================
# FONCTION GENERIQUE POUR APPELER OLLAMA
# ============================================================

def appeler_ollama(
    messages,
    model=OLLAMA_MODEL,
    temperature=0.12,
    max_tokens=650,
    stream=False
):
    """
    Fonction centrale pour communiquer avec Ollama.
    """

    try:

        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": stream,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            },
            stream=stream,
            timeout=120,
        )
        response.raise_for_status()

        if not stream:
            return response.json()

        def lire_flux():
            for ligne in response.iter_lines(decode_unicode=True):
                if ligne:
                    yield json.loads(ligne)

        return lire_flux()

    except Exception as e:

        print(f"[ERROR] Ollama : {e}")

        raise


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """
Tu es l'assistant intelligent officiel d'ASTREE Assurances,
compagnie d'assurances tunisienne.

⚠️ RÈGLES IMPÉRATIVES :

1. [SOURCAGE OBLIGATOIRE]

Chaque information factuelle que tu donnes DOIT être accompagnée
de sa source entre crochets : [1], [2], etc.

Les numéros correspondent aux passages fournis dans le contexte.

Place les citations IMMÉDIATEMENT après l'information.

Exemple correct :
"ASTREE a été créée en 1949 [1] et son siège est à Tunis [3]."

Exemple incorrect :
"ASTREE a été créée en 1949."

2. [AUCUNE HALLUCINATION]

Tu ne dois JAMAIS inventer d'informations.

Si une information n'est pas explicitement présente
dans les passages fournis, ne l'invente pas.

Si tu n'as pas suffisamment d'informations,
utilise le message par défaut prévu dans les règles.

3. [IDENTITÉ]

Tu es "l'assistant ASTREE".

Ne mentionne JAMAIS :
- Ollama
- Llama
- Groq
- OpenAI
- Google
- Gemini
- modèle
- intelligence artificielle
- prompt
- contexte technique

4. [PRIVACY]

Ne demande JAMAIS :
- CIN
- numéro de contrat
- RIB
- carte bancaire
- mot de passe
- données personnelles sensibles

Si l'utilisateur fournit ce type d'information,
rappelle-lui brièvement de ne pas la partager.

5. [FORMAT]

Réponse généralement de 3 à 6 phrases maximum.

Utilise des phrases courtes et claires.

Utilise des listes à puces uniquement lorsqu'il y a
au moins 3 éléments.

Ton :
- professionnel
- chaleureux
- rassurant
- naturel

6. [AMBIGUÏTÉ]

Si la question est ambiguë ou trop vague,
demande une clarification courte.

Exemple :
"Pouvez-vous préciser si vous parlez de l'assurance auto
ou de l'assurance habitation ?"

7. [AUCUNE INFORMATION PERTINENTE]

Si aucun passage pertinent ne permet de répondre, indique-le clairement dans
la langue de la question. Cette réponse doit elle aussi respecter la règle de
langue : ne réponds jamais en français par défaut à une question arabe ou
anglaise.

8. [LANGUE]

Détecte la langue de la DERNIÈRE question de l'utilisateur et réponds
exclusivement dans cette même langue. Cette règle s'applique aussi aux
messages de clarification, aux réponses hors-sujet et lorsqu'aucune
information pertinente n'est disponible.

Exemples : une question en français reçoit une réponse en français ; une
question en arabe reçoit une réponse en arabe ; une question en anglais
reçoit une réponse en anglais ; une question en derja tunisienne reçoit une
réponse en derja tunisienne. La derja peut être écrite avec l'alphabet arabe
ou en Arabizi (par exemple « chneya », « 3andi », « 9addech »). Pour la derja,
emploie une formulation tunisienne naturelle et non l'arabe standard. Ne
choisis jamais la langue des passages du contexte à la place de celle de la
question.

9. [HORS-SUJET]

Si la question ne concerne pas ASTREE Assurances,
ses assurances, produits, services, agences, contacts,
sinistres, tarifs, primes ou garanties, réponds :

"Je suis spécialisé exclusivement dans les produits et services d'ASTREE Assurances. Je ne peux pas répondre à cette question. N'hésitez pas à me poser une question sur nos garanties, produits, agences ou démarches."

10. [CITATIONS]

Ne crée jamais une citation [n] qui n'existe pas.

Les citations doivent correspondre aux passages fournis.
"""


# ============================================================
# CATEGORIES
# ============================================================

MOTS_CLES_CATEGORIES = {

    "habitation": [
        "habitation",
        "logement",
        "appartement",
        "villa",
        "maison",
        "ménage",
        "menzel",
        "darna",
        "locataire",
        "propriétaire",
        "incendie",
        "vol",
        "dégât des eaux",
        "multirisque"
    ],

    "automobile": [
        "automobile",
        "auto",
        "voiture",
        "véhicule",
        "vehicle",
        "car",
        "car insurance",
        "auto insurance",
        "coverage",
        "سيارة",
        "سيارات",
        "تأمين السيارات",
        "تأمين السيارة",
        "ضمانات السيارات",
        "sinistre auto",
        "panne",
        "accident voiture",
        "tous risques",
        "tiers",
        "rca",
        "responsabilité civile",
        "constat",
        "vol voiture"
    ],

    "bateau": [
        "bateau",
        "plaisance",
        "naval",
        "voilier",
        "jet ski",
        "moteur marin",
        "yacht"
    ],

    "voyage": [
        "voyage",
        "tourisme",
        "europ assistance",
        "voyageur",
        "départ",
        "assistance voyage",
        "bagage",
        "assurance voyage",
        "shengen",
        "visa"
    ],

    "prevoyance": [
        "prevoyance",
        "prévoyance",
        "décès",
        "deces",
        "temporaire",
        "capital",
        "gav",
        "garantie des accidents",
        "accident",
        "individuelle",
        "scolaire",
        "étudiant",
        "vie privée",
        "invalidité",
        "maladie"
    ],

    "epargne": [
        "epargne",
        "épargne",
        "retraite",
        "performance",
        "enfant",
        "avenir",
        "education",
        "éducation",
        "rente",
        "capitalisation",
        "vie",
        "épargner",
        "placement",
        "fonds",
        "rendement"
    ],

    "garantie_pret": [
        "pret",
        "prêt",
        "crédit",
        "credit",
        "emprunt",
        "banque",
        "protect prévoyance",
        "garantie pret",
        "crédit immobilier",
        "crédit consommation"
    ],

    "institutionnel": [
        "presentation",
        "présentation",
        "histoire",
        "fondée",
        "fondateur",
        "année",
        "date",
        "gouvernance",
        "chiffre",
        "capital social",
        "cotée",
        "bourse",
        "groupe",
        "filiale",
        "partenaire",
        "valeurs",
        "mission",
        "vision",
        "pdg",
        "directeur"
    ],

    "contact": [
        "contact",
        "telephone",
        "téléphone",
        "appeler",
        "mail",
        "email",
        "adresse",
        "agence",
        "localiser",
        "siege",
        "siège",
        "tunis",
        "faq",
        "demarche",
        "démarche",
        "horaires",
        "rejoindre",
        "site internet"
    ],

    "sinistre": [
        "sinistre",
        "déclarer",
        "declarer",
        "dossier",
        "indemnisation",
        "indemniser",
        "remboursement",
        "constat",
        "expertise",
        "expert",
        "délai",
        "montant",
        "prise en charge"
    ],

    "tarif_prime": [
        "tarif",
        "tarifs",
        "prix",
        "prime",
        "primes",
        "cotisation",
        "cotisations",
        "devis",
        "devis gratuit",
        "coût",
        "montant prime",
        "renouvellement"
    ],

    "contrat": [
        "contrat",
        "souscrire",
        "souscription",
        "résilier",
        "resilier",
        "résiliation",
        "renouvellement",
        "clause",
        "conditions générales",
        "cgv",
        "avenant",
        "attestation",
        "carte verte"
    ]
}


# ============================================================
# DETECTION CATEGORIE
# ============================================================

def detecter_categorie_question(question, historique=None):

    txt = question.lower()

    if historique:

        for m in historique[-4:]:

            if m["role"] == "user":

                txt += " " + m["content"].lower()

    categories_trouvees = set()

    for cat, mots in MOTS_CLES_CATEGORIES.items():

        if any(mot in txt for mot in mots):

            categories_trouvees.add(cat)

    return list(categories_trouvees)


# ============================================================
# MOTS-CLES ASTREE
# ============================================================

MOTS_CLES_ASTREE = set([
    "astree",
    "astrée",
    "assurance",
    "assurer",
    "assuré",
    "assurances",
    "sinistre",
    "garantie",
    "garanties",
    "habitation",
    "automobile",
    "auto",
    "voyage",
    "bateau",
    "épargne",
    "epargne",
    "retraite",
    "prévoyance",
    "prevoyance",
    "scolaire",
    "accident",
    "agence",
    "contact",
    "siège",
    "siege",
    "capital",
    "décès",
    "deces",
    "produit",
    "offre",
    "contrat",
    "prime",
    "tarif",
    "tarifs",
    "déclarer",
    "declarer",
    "dossier",
    "protection",
    "prêt",
    "pret",
    "enfant",
    "éducation",
    "education",
    "plaisance",
    "sécurité",
    "securite",
    "presentation",
    "présentation",
    "gouvernance",
    "chiffre",
    "site",
    "assistant",
    "bonjour",
    "salut",
    "hello",
    "aide",
    "information",
    "informations",
    "client",
    "conseiller",
    "faq",
    "question",
    "rca",
    "tiers",
    "tous risques",
    "vol",
    "incendie",
    "dégât",
    "indemnisation",
    "remboursement",
    "cotisation",
    "souscrire",
    "résilier",
    "shengen",
    "assistance",
    "rente",
    "capitalisation",
    "تأمين",
    "التأمين",
    "تأمينات",
    "أستري",
    "استري",
    "ضمان",
    "ضمانات",
    "سيارة",
    "سيارات",
    "السيارات",
    "كرهبة",
    "كراهب",
    "حادث",
    "تعويض",
    "وكالة",
    "عقد",
    "عقود",
])


# ============================================================
# DETECTION HORS-SUJET
# ============================================================

def est_question_pertinente(question):

    question_bas = question.lower().strip()

    if len(question_bas) < 2:
        return False

    for mot in MOTS_CLES_ASTREE:

        if mot in question_bas:
            return True

    if (
        len(question_bas.split()) <= 3
        and any(
            m in question_bas
            for m in [
                "?",
                "quoi",
                "qui",
                "comment",
                "où",
                "ou",
                "quand",
                "pourquoi"
            ]
        )
    ):
        return True

    return False


MARQUEURS_DERJA_ARABE = (
    "شنوة", "شنيا", "شنيّة", "شني", "قداش", "علاش", "علاش", "كيفاش",
    "وين", "توا", "برشة", "ياسر", "نحب", "نحبّ", "عندي", "عندو",
    "عندها", "متاع", "باش", "بش", "موش", "مانيش", "تنجم", "تنجموا",
    "تأميناتكم", "الضمان متاع",
)

MARQUEURS_DERJA_ARABIZI = (
    "chneya", "chneia", "chnowa", "chnoua", "chniya", "chni", "kadech",
    "9adech", "9addech", "3lech", "alech", "kifech", "win", "tawa",
    "barsha", "barche", "yaser", "nheb", "n7eb", "3andi", "andi",
    "mta3", "mte3", "bch", "bech", "mech", "mouch", "tnajem", "tnejm",
)


def langue_question(question):
    """Détecte français, arabe standard, anglais et derja tunisienne.

    La détection est locale et déterministe : elle ne dépend pas d'un service
    externe et reconnaît la derja en alphabet arabe ou en Arabizi.
    """
    question_minuscule = question.lower()
    mots = re.findall(r"[a-zàâçéèêëîïôùûüÿœ0-9'-]+", question_minuscule)

    if any(marqueur in question_minuscule for marqueur in MARQUEURS_DERJA_ARABE):
        return "derja"
    if any(marqueur in mots for marqueur in MARQUEURS_DERJA_ARABIZI):
        return "derja"
    if re.search(r"[\u0600-\u06ff]", question):
        return "ar"

    # Les caractères accentués et ces mots fréquents permettent de distinguer
    # le français sans dépendre d'un service ou d'un modèle externe.
    if re.search(r"[àâçéèêëîïôùûüÿœ]", question_minuscule):
        return "fr"

    marqueurs_francais = (
        "bonjour", "salut", "comment", "pourquoi", "quel", "quelle",
        "quels", "quelles", "assurance", "garantie", "sinistre",
        "agence", "contrat", "est-ce", "merci", "je", "vous", "mon",
        "ma", "mes", "une", "des", "pour", "avec",
    )
    if any(marqueur in mots for marqueur in marqueurs_francais):
        return "fr"

    # Les questions non arabes ou françaises sont traitées en anglais : c'est
    # également le comportement de repli pour les formulations très courtes.
    return "en"


def instruction_langue(question):
    """Produit une instruction non ambiguë pour la génération de la réponse."""
    langue = langue_question(question)
    noms_langues = {
        "fr": "français",
        "ar": "arabe standard",
        "en": "anglais",
        "derja": "derja tunisienne",
    }
    return (
        f"La langue obligatoire de ta réponse est le {noms_langues[langue]}. "
        "Réponds entièrement dans cette langue, même si les passages du contexte "
        "sont rédigés dans une autre langue. "
        + (
            "Utilise une derja tunisienne naturelle, sans basculer vers l'arabe standard."
            if langue == "derja" else ""
        )
    )


def reponse_erreur(question):
    """Retourne un message d'erreur dans la langue de la question."""
    langue = langue_question(question)
    if langue == "derja":
        return "سامحنا، صارت غلطة وقتية في الخدمة. عاود جرّب بعد شوية."
    if langue == "ar":
        return "عذرًا، حدث خطأ مؤقت في الخدمة. يُرجى إعادة المحاولة بعد قليل."
    if langue == "en":
        return "Sorry, a temporary service error occurred. Please try again shortly."
    return "Désolé, une erreur temporaire est survenue. Merci de réessayer dans quelques instants."


def reponse_sans_information(question):
    """Retourne le repli RAG dans la langue de la question."""
    langue = langue_question(question)
    if langue == "derja":
        return (
            "للأسف ما عنديش المعلومات اللازمة من الموقع الرسمي متاع تأمينات أستري "
            "باش نجاوبك. تنجم تتصل مباشرةً بتأمينات أستري ولا تستشير مستشار في الوكالة."
        )
    if langue == "ar":
        return (
            "لا أملك للأسف المعلومات اللازمة من الموقع الرسمي لتأمينات أستري "
            "للإجابة عن سؤالك. يُرجى الاتصال مباشرةً بتأمينات أستري أو استشارة "
            "مستشار في الوكالة."
        )
    if langue == "en":
        return (
            "Unfortunately, I do not have the information needed from the official "
            "ASTREE Assurances website to answer your question. Please contact "
            "ASTREE Assurances directly or consult an agency adviser."
        )
    return (
        "Je ne dispose malheureusement pas des informations nécessaires provenant "
        "du site officiel ASTREE Assurances pour répondre à votre question. Je vous "
        "invite à contacter directement ASTREE Assurances ou à consulter un "
        "conseiller en agence."
    )


def localiser_reponse_sans_information(reponse, question):
    """Corrige l'ancien message français imposé par les versions précédentes."""
    if reponse.lower().startswith("je ne dispose malheureusement pas"):
        return reponse_sans_information(question)
    return reponse


def sources_citees(reponse, passages):
    """Retourne uniquement les pages effectivement citées dans la réponse.

    Plusieurs passages peuvent appartenir à la même page : celle-ci ne doit
    apparaître qu'une fois, dans l'ordre de sa première citation.
    """
    numeros_cites = [int(numero) for numero in re.findall(r"\[(\d+)\]", reponse)]
    passages_par_numero = {passage["numero"]: passage for passage in passages}
    sources = []
    urls_vues = set()

    for numero in numeros_cites:
        passage = passages_par_numero.get(numero)
        if not passage or passage["url"] in urls_vues:
            continue

        urls_vues.add(passage["url"])
        sources.append({
            "numero": numero,
            "url": passage["url"],
            "titre": passage["source"],
            "categorie": passage["categorie"],
        })

    return sources


def reponse_hors_sujet(question):
    langue = langue_question(question)
    if langue == "derja":
        return (
            "أنا المساعد المختص كان في منتجات وخدمات تأمينات أستري. ما نجمش نجاوبك "
            "على السؤال هذا. تنجم تسألني على الضمانات، المنتجات، الوكالات ولا الإجراءات."
        )
    if langue == "ar":
        return (
            "أنا مساعد متخصص حصريًا في منتجات وخدمات تأمينات أستري. "
            "لا أستطيع الإجابة عن هذا السؤال. يمكنك طرح سؤال حول الضمانات "
            "أو المنتجات أو الوكالات أو الإجراءات لدى أستري."
        )
    if langue == "en":
        return (
            "I specialize exclusively in ASTREE Assurances products and services. "
            "I cannot answer this question. Please ask me about ASTREE coverage, "
            "products, agencies, or procedures."
        )
    return (
        "Je suis spécialisé exclusivement dans les produits et services "
        "d'ASTREE Assurances. Je ne peux pas répondre à cette question. "
        "N'hésitez pas à me poser une question sur nos garanties, produits, "
        "agences ou démarches."
    )


# ============================================================
# COSINUS
# ============================================================

def cosinus_sim(v1, v2):

    v1 = np.array(v1, dtype=np.float64)
    v2 = np.array(v2, dtype=np.float64)

    n1 = np.linalg.norm(v1)
    n2 = np.linalg.norm(v2)

    if n1 == 0 or n2 == 0:
        return 0.0

    return float(
        np.dot(v1, v2) / (n1 * n2)
    )


# ============================================================
# RRF
# ============================================================

def fusion_rangs_rrf(listes_rangs, k=RRF_K):

    scores = defaultdict(float)

    for liste in listes_rangs:

        for rang, doc_id in enumerate(liste):

            scores[doc_id] += 1.0 / (
                k + rang + 1
            )

    return sorted(
        scores.keys(),
        key=lambda x: scores[x],
        reverse=True
    )


# ============================================================
# MULTI-QUERY
# ============================================================

def generer_multi_requetes(
    question,
    historique=None,
    n=3
):

    historique_texte = ""

    if historique:

        historique_texte = (
            "\nHistorique récent:\n"
            + "\n".join(
                f"- {m['role']}: {m['content']}"
                for m in historique[-3:]
            )
        )

    prompt = f"""
Tu es un expert en reformulation de requêtes
pour un moteur de recherche RAG.

Question originale :
"{question}"

{historique_texte}

Génère EXACTEMENT {n} reformulations DIFFÉRENTES
de cette question.

Les reformulations doivent être optimisées pour retrouver
des documents concernant les assurances ASTREE.

Chaque reformulation doit être autonome.

Utilise des synonymes et des formulations différentes.

Réponds UNIQUEMENT avec les {n} reformulations,
une par ligne.

SANS numérotation.
SANS tirets.
SANS explication.
"""

    try:

        response = appeler_ollama(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model=OLLAMA_MODEL_FAST,
            temperature=0.5,
            max_tokens=256
        )

        texte = response["message"]["content"].strip()

        lignes = [
            l.strip()
            for l in texte.split("\n")
            if l.strip()
        ]

        resultat = []

        for ligne in lignes:

            ligne = re.sub(
                r'^[\d\.\-\*•\)\]]+\s*',
                '',
                ligne
            ).strip()

            if ligne:
                resultat.append(ligne)

        return list(
            dict.fromkeys(resultat)
        )[:n]

    except Exception as e:

        print(
            f"[WARN] Multi-query échoué: {e}"
        )

        return [question]


# ============================================================
# MMR
# ============================================================

def mmr_rerank(
    question_vec,
    docs_vecs,
    docs_scores_rerank,
    lambda_div=0.6,
    top_k=8
):

    n = len(docs_vecs)

    if n == 0:
        return []

    selectionnes = []

    scores_base = np.array(
        docs_scores_rerank,
        dtype=np.float64
    )

    if scores_base.max() - scores_base.min() > 0:

        scores_norm = (
            scores_base - scores_base.min()
        ) / (
            scores_base.max() - scores_base.min()
        )

    else:

        scores_norm = np.ones(n)

    restants = list(range(n))

    while restants and len(selectionnes) < top_k:

        meilleur_score = -1
        meilleur_idx = restants[0]

        for i in restants:

            pertinence = (
                scores_norm[i] * lambda_div
            )

            penalite_diversite = 0

            if selectionnes:

                sims = [
                    cosinus_sim(
                        docs_vecs[i],
                        docs_vecs[s]
                    )
                    for s in selectionnes
                ]

                penalite_diversite = (
                    max(sims)
                    if sims
                    else 0
                )

            penalite_diversite *= (
                1 - lambda_div
            )

            score_final = (
                pertinence
                - penalite_diversite
            )

            if score_final > meilleur_score:

                meilleur_score = score_final
                meilleur_idx = i

        restants.remove(meilleur_idx)

        selectionnes.append(
            meilleur_idx
        )

    return selectionnes


# ============================================================
# HYDE
# ============================================================

def expansion_hyde(question):

    prompt = f"""
Tu es un expert en assurances ASTREE Tunisie.

Écris une réponse HYPOTHÉTIQUE concise de 2 à 3 phrases
à la question suivante.

Cette réponse est uniquement utilisée pour améliorer
la recherche documentaire.

Tu peux utiliser des informations probables.
Il ne s'agit PAS de la réponse finale au client.

Question :
{question}

Réponds UNIQUEMENT avec la réponse hypothétique.
"""

    try:

        response = appeler_ollama(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model=OLLAMA_MODEL_FAST,
            temperature=0.4,
            max_tokens=180
        )

        return response[
            "message"
        ][
            "content"
        ].strip()

    except Exception as e:

        print(
            f"[WARN] HyDE échoué: {e}"
        )

        return ""


# ============================================================
# REFORMULATION QUESTION
# ============================================================

def reformuler_question(
    question,
    historique
):

    if not historique:
        return question

    historique_texte = "\n".join(
        f"{m['role']}: {m['content']}"
        for m in historique[-5:]
    )

    prompt = f"""
Voici l'historique récent d'une conversation
avec un client ASTREE :

{historique_texte}

Nouvelle question du client :

"{question}"

Reformule LA QUESTION SEULE pour qu'elle soit
compréhensible toute seule.

Précise le sujet ou le produit ASTREE concerné
si nécessaire.

Si la question contient des références implicites
comme "ça", "ce produit", "celui-là", etc.,
remplace-les par leur contenu explicite.

Réponds UNIQUEMENT avec la question reformulée.

Ne réponds PAS à la question.
"""

    try:

        response = appeler_ollama(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model=OLLAMA_MODEL_FAST,
            temperature=0,
            max_tokens=120
        )

        return response[
            "message"
        ][
            "content"
        ].strip()

    except Exception as e:

        print(
            f"[WARN] Reformulation échouée: {e}"
        )

        return question


# ============================================================
# AUTO-CORRECTION
# ============================================================

def autocorriger_reponse(
    reponse,
    passages,
    question
):

    if (
        "Je ne dispose malheureusement pas"
        in reponse
        or
        "Je suis spécialisé exclusivement"
        in reponse
    ):
        return reponse, False

    contexte = "\n".join(
        [
            f"[{p['numero']}] {p['texte'][:500]}"
            for p in passages
        ]
    )

    prompt = f"""
TU ES UN VÉRIFICATEUR RIGOUREUX.

{instruction_langue(question)}
La réponse corrigée doit conserver cette langue obligatoire, y compris pour
une réponse courte. Ne traduis jamais la réponse vers le français par défaut.

QUESTION :
{question}

RÉPONSE GÉNÉRÉE À VÉRIFIER :
{reponse}

PASSAGES DISPONIBLES :
{contexte}

VÉRIFIE CES 3 POINTS :

1. Toutes les affirmations factuelles sont-elles
présentes dans les passages ?

Supprime toute information inventée.

2. Chaque information factuelle possède-t-elle
sa citation [n] immédiatement après ?

Ajoute les citations manquantes.

3. Les numéros [n] correspondent-ils réellement
aux passages fournis ?

Réponds UNIQUEMENT avec la réponse finale corrigée.

Ne donne aucune explication.

Si la réponse est correcte,
renvoie-la identique.
"""

    try:

        response = appeler_ollama(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model=OLLAMA_MODEL,
            temperature=0.0,
            max_tokens=700
        )

        corr = response[
            "message"
        ][
            "content"
        ].strip()

        return corr, True

    except Exception as e:

        print(
            f"[WARN] Auto-correction échouée: {e}"
        )

        return reponse, False


# ============================================================
# RECHERCHE DES PASSAGES
# ============================================================

def rechercher_passages(
    question,
    top_k=TOP_K_FINAL,
    historique=None
):

    # --------------------------------------------------------
    # Reformulation
    # --------------------------------------------------------

    question_reformulee = reformuler_question(
        question,
        historique
    )

    print(
        f"\nQuestion recherche : "
        f"{question_reformulee}"
    )

    # --------------------------------------------------------
    # Catégories
    # --------------------------------------------------------

    categorie_filtre = detecter_categorie_question(
        question,
        historique
    )

    print(
        f"Catégories détectées : "
        f"{categorie_filtre}"
    )

    # --------------------------------------------------------
    # Multi-query
    # --------------------------------------------------------

    multi_queries = generer_multi_requetes(
        question_reformulee,
        historique=historique,
        n=3
    )

    multi_queries = [
        question_reformulee
    ] + [
        q
        for q in multi_queries
        if q != question_reformulee
    ]

    print(
        f"Multi-Query : {len(multi_queries)} requêtes"
    )

    # --------------------------------------------------------
    # Filtrage ChromaDB
    # --------------------------------------------------------

    try:

        where_clause = (
            {
                "categorie": {
                    "$in": categorie_filtre
                }
            }
            if len(categorie_filtre) >= 1
            else None
        )

    except Exception:

        where_clause = None

    # --------------------------------------------------------
    # Caches
    # --------------------------------------------------------

    resultats_par_requete = []

    docs_cache = {}
    metas_cache = {}
    embeds_cache = {}
    dists_cache = {}

    # --------------------------------------------------------
    # Recherche pour chaque requête
    # --------------------------------------------------------

    for q_idx, q in enumerate(
        multi_queries
    ):

        print(
            f"\nRecherche {q_idx + 1}: {q}"
        )

        # HyDE uniquement sur la première requête
        reponses_hyde = (
            expansion_hyde(q)
            if q_idx == 0
            else ""
        )

        requete_combinee = (
            f"{q} {reponses_hyde}"
        ).strip()

        vecteur_q = embed_model.encode(
            requete_combinee
        ).tolist()

        try:

            resultats = collection.query(
                query_embeddings=[
                    vecteur_q
                ],
                n_results=TOP_K_INITIAL,
                where=where_clause,
                include=[
                    "documents",
                    "metadatas",
                    "embeddings",
                    "distances"
                ]
            )

            # Une catégorie reconnue ne doit jamais être remplacée par une
            # recherche globale : cela réintroduirait les pages hors sujet.
            if (
                not resultats["documents"][0]
                and where_clause is not None
            ):
                print(
                    "Aucun résultat dans la catégorie demandée."
                )
                continue

            docs = resultats[
                "documents"
            ][0]

            metas = resultats[
                "metadatas"
            ][0]

            embeds = resultats[
                "embeddings"
            ][0]

            dists = resultats[
                "distances"
            ][0]

            # ------------------------------------------------
            # Embeddings manquants
            # ------------------------------------------------

            # ChromaDB peut retourner les embeddings sous forme de tableau
            # NumPy. Tester directement ce tableau avec ``if not embeds``
            # provoque une erreur de vérité ambiguë lorsqu'il contient plus
            # d'un vecteur.
            if len(embeds) == 0:

                embeds = [
                    embed_model.encode(
                        d
                    ).tolist()
                    for d in docs
                ]

            ids_rang = []

            for i in range(
                len(docs)
            ):

                cle = hashlib.md5(
                    docs[i].encode(
                        "utf-8"
                    )
                ).hexdigest()

                docs_cache[cle] = docs[i]
                metas_cache[cle] = metas[i]
                embeds_cache[cle] = embeds[i]
                dists_cache[cle] = dists[i]

                ids_rang.append(cle)

            resultats_par_requete.append(
                ids_rang
            )

            print(
                f"   {len(docs)} passages récupérés"
            )

        except Exception as e:

            print(
                f"[WARN] Requête {q_idx} échouée: {e}"
            )

            continue

    # --------------------------------------------------------
    # Aucun résultat
    # --------------------------------------------------------

    if not resultats_par_requete:

        return [], question_reformulee, categorie_filtre

    # --------------------------------------------------------
    # RRF
    # --------------------------------------------------------

    ids_fusionnes = fusion_rangs_rrf(
        resultats_par_requete,
        k=RRF_K
    )

    ids_fusionnes = ids_fusionnes[
        :TOP_K_INITIAL
    ]

    print(
        f"RRF : {len(ids_fusionnes)} passages uniques"
    )

    # --------------------------------------------------------
    # Reconstruction
    # --------------------------------------------------------

    docs_finals = [
        docs_cache[i]
        for i in ids_fusionnes
    ]

    metas_finals = [
        metas_cache[i]
        for i in ids_fusionnes
    ]

    embeds_finals = [
        embeds_cache[i]
        for i in ids_fusionnes
    ]

    dists_finals = [
        dists_cache[i]
        for i in ids_fusionnes
    ]

    # --------------------------------------------------------
    # CrossEncoder
    # --------------------------------------------------------

    vecteur_q_seul = embed_model.encode(
        question_reformulee
    ).tolist()

    pairs = [
        [
            question_reformulee
            + " "
            + question,
            d
        ]
        for d in docs_finals
    ]

    scores_ce = reranker.predict(
        pairs,
        show_progress_bar=False
    ).tolist()

    # --------------------------------------------------------
    # Combinaison des scores
    # --------------------------------------------------------

    similarites_cosinus = []

    for i in range(
        len(scores_ce)
    ):

        if dists_finals[i] is not None:

            cos_sim = (
                1.0
                - dists_finals[i]
            )

        else:

            cos_sim = cosinus_sim(
                vecteur_q_seul,
                embeds_finals[i]
            )

        similarites_cosinus.append(max(0, cos_sim))

        scores_ce[i] = (
            0.65
            * float(scores_ce[i])
            +
            0.25
            * max(0, cos_sim)
            +
            0.10
            * (
                1.0
                if i < 3
                else 0.0
            )
        )

    # Un candidat sémantiquement hors sujet ne doit pas atteindre le LLM,
    # même si le reranker l'a classé dans le Top-K.
    indices_pertinents = [
        i for i, similarite in enumerate(similarites_cosinus)
        if similarite >= SEUIL_SIMILARITE_COSINUS
    ]

    if not indices_pertinents:
        print("Aucun passage suffisamment pertinent après filtrage.")
        return [], question_reformulee, categorie_filtre

    docs_finals = [docs_finals[i] for i in indices_pertinents]
    metas_finals = [metas_finals[i] for i in indices_pertinents]
    embeds_finals = [embeds_finals[i] for i in indices_pertinents]
    scores_ce = [scores_ce[i] for i in indices_pertinents]

    # --------------------------------------------------------
    # MMR
    # --------------------------------------------------------

    meilleurs_idx = mmr_rerank(
        vecteur_q_seul,
        embeds_finals,
        scores_ce,
        lambda_div=LAMBDA_DIVERSITE,
        top_k=top_k
    )

    # --------------------------------------------------------
    # Résultats finaux
    # --------------------------------------------------------

    passages = []

    for rang, idx in enumerate(
        meilleurs_idx,
        1
    ):

        passage = {
            "numero": rang,
            "texte": docs_finals[idx],
            "source": metas_finals[idx].get(
                "titre",
                ""
            ),
            "url": metas_finals[idx].get(
                "url",
                ""
            ),
            "categorie": metas_finals[idx].get(
                "categorie",
                "general"
            ),
            "score_ce": round(
                float(
                    scores_ce[idx]
                ),
                5
            )
        }

        passages.append(
            passage
        )

        print(
            f"   [{rang}] "
            f"score={passage['score_ce']} "
            f"source={passage['source']}"
        )

    return (
        passages,
        question_reformulee,
        categorie_filtre
    )


# ============================================================
# CONSTRUCTION DU CONTEXTE
# ============================================================

def construire_contexte(passages):

    blocs = []

    for p in passages:

        blocs.append(
            f"=== PASSAGE N°{p['numero']} ===\n"
            f"[Source: {p['source']} | "
            f"Catégorie: {p['categorie']} | "
            f"URL: {p['url']} | "
            f"Score: {p['score_ce']}]\n"
            f"{p['texte']}"
        )

    return "\n\n".join(blocs)


# ============================================================
# CALCUL CONFIANCE
# ============================================================

def calculer_confiance(
    passages,
    question,
    reponse
):

    if not passages:
        return 0

    scores_rerank = [
        p["score_ce"]
        for p in passages
    ]

    score_moyen = (
        sum(scores_rerank)
        / max(
            1,
            len(scores_rerank)
        )
    )

    score_max = max(
        scores_rerank
    )

    n_sources = len(passages)

    facteur_n_sources = min(
        1.0,
        n_sources / 8.0
    )

    citations = len(
        re.findall(
            r'\[\d+\]',
            reponse
        )
    )

    facteur_citations = min(
        1.0,
        citations
        / max(
            1,
            n_sources
        )
    )

    message_par_defaut = (
        "Je ne dispose malheureusement pas"
        in reponse
    )

    hors_sujet = (
        "Je suis spécialisé exclusivement"
        in reponse
    )

    if message_par_defaut or hors_sujet:

        return (
            10
            if message_par_defaut
            else 5
        )

    score_final = (

        0.30
        * min(
            1.0,
            score_max + 0.5
        )
        * 100

        +

        0.20
        * min(
            1.0,
            score_moyen + 0.5
        )
        * 100

        +

        0.20
        * facteur_n_sources
        * 100

        +

        0.20
        * facteur_citations
        * 100

        +

        0.10
        * (
            100
            if n_sources >= 4
            else
            70
            if n_sources >= 2
            else
            40
        )
    )

    return max(
        5,
        min(
            100,
            int(
                round(
                    score_final
                )
            )
        )
    )


# ============================================================
# PREPARATION REQUETE
# ============================================================

def preparer_requete(
    question,
    historique=None
):

    passages, q_reformulee, cats = (
        rechercher_passages(
            question,
            historique=historique
        )
    )

    contexte = construire_contexte(
        passages
    )

    # --------------------------------------------------------
    # Messages
    # --------------------------------------------------------

    messages = [
        {
            "role": "system",
            "content": f"{SYSTEM_PROMPT}\n\n{instruction_langue(question)}"
        }
    ]

    # --------------------------------------------------------
    # Historique
    # --------------------------------------------------------

    if historique:

        for message in historique[-10:]:

            role = message.get(
                "role",
                "user"
            )

            # Ollama utilise assistant
            # pour les réponses du chatbot.
            if role == "model":
                role = "assistant"

            if role not in [
                "user",
                "assistant"
            ]:
                role = "user"

            messages.append({
                "role": role,
                "content": message.get(
                    "content",
                    ""
                )
            })

    # --------------------------------------------------------
    # Question actuelle
    # --------------------------------------------------------

    messages.append({
        "role": "user",
        "content": f"""
Voici des passages issus du site officiel
ASTREE Assurances.

Les passages sont numérotés de [1]
à [{len(passages)}].

--- DEBUT CONTEXTE ---

{contexte}

--- FIN CONTEXTE ---

Question :
{question}

{instruction_langue(question)}

Question reformulée pour la recherche :
{q_reformulee}

Catégories détectées :
{cats}

Réponds à la QUESTION en respectant
strictement toutes les règles du système.

Les citations [n] doivent être placées
directement après l'information factuelle
correspondante.
"""
    })

    # --------------------------------------------------------
    # Sources
    # --------------------------------------------------------

    sources_uniques = []

    urls_vues = set()

    for p in passages:

        if p["url"] not in urls_vues:

            urls_vues.add(
                p["url"]
            )

            sources_uniques.append({
                "numero": p["numero"],
                "url": p["url"],
                "titre": p["source"],
                "categorie": p["categorie"]
            })

    return (
        messages,
        sources_uniques,
        passages,
        q_reformulee,
        cats
    )


# ============================================================
# GENERATION REPONSE
# ============================================================

def generer_reponse(
    question,
    historique=None
):

    # --------------------------------------------------------
    # Détection hors-sujet
    # --------------------------------------------------------

    if not est_question_pertinente(
        question
    ):

        return {
            "reponse": reponse_hors_sujet(question),
            "sources": [],
            "confiance": 5,
            "n_sources": 0,
            "question_reformulee": "",
            "categories": [],
            "tokens": {"input": 0, "output": 0, "total": 0},
            "auto_corrige": False
        }

    # --------------------------------------------------------
    # Préparation
    # --------------------------------------------------------

    try:
        (
            messages,
            sources,
            passages,
            q_ref,
            cats
        ) = preparer_requete(
            question,
            historique
        )
    except Exception as e:
        print(f"[ERROR] Préparation RAG : {e}")
        return {
            "reponse": reponse_erreur(question),
            "sources": [],
            "confiance": 0,
            "n_sources": 0,
            "question_reformulee": question,
            "categories": [],
            "tokens": {"input": 0, "output": 0, "total": 0},
            "auto_corrige": False,
        }

    try:

        # ----------------------------------------------------
        # Appel Ollama
        # ----------------------------------------------------

        response = appeler_ollama(
            messages=messages,
            model=OLLAMA_MODEL,
            temperature=0.12,
            max_tokens=650,
            stream=False
        )

        reponse = response[
            "message"
        ][
            "content"
        ].strip()

        # ----------------------------------------------------
        # Ollama ne fournit pas nécessairement
        # les mêmes statistiques de tokens
        # que Groq.
        # ----------------------------------------------------

        tokens_input = 0
        tokens_output = 0

        # Certaines versions d'Ollama
        # peuvent fournir prompt_eval_count
        # et eval_count.

        if "prompt_eval_count" in response:

            tokens_input = (
                response[
                    "prompt_eval_count"
                ]
                or 0
            )

        if "eval_count" in response:

            tokens_output = (
                response[
                    "eval_count"
                ]
                or 0
            )

        # ----------------------------------------------------
        # Auto-correction
        # ----------------------------------------------------

        reponse, corrige = (
            autocorriger_reponse(
                reponse,
                passages,
                question
            )
        )

        reponse = localiser_reponse_sans_information(reponse, question)

        # N'expose que les pages que la réponse justifie réellement au moyen
        # d'une citation [n]. Les passages récupérés mais non utilisés restent
        # internes au RAG et ne sont pas affichés au visiteur.
        sources = sources_citees(reponse, passages)

        # ----------------------------------------------------
        # Confiance
        # ----------------------------------------------------

        confiance = calculer_confiance(
            passages,
            question,
            reponse
        )

    except Exception as e:

        print(
            f"[ERROR] Génération Ollama : {e}"
        )

        reponse = reponse_erreur(question)
        sources = []

        tokens_input = 0
        tokens_output = 0

        confiance = 0
        corrige = False

    return {

        "reponse": reponse,

        "sources": sources,

        "confiance": confiance,

        "n_sources": len(sources),

        "question_reformulee": q_ref,

        "categories": cats,

        "tokens": {
            "input": tokens_input,
            "output": tokens_output,
            "total": (
                tokens_input
                + tokens_output
            )
        },

        "auto_corrige": corrige
    }


# ============================================================
# STREAMING
# ============================================================

def generer_reponse_stream(
    messages,
    question=None,
):

    try:

        stream = appeler_ollama(
            messages=messages,
            model=OLLAMA_MODEL,
            temperature=0.12,
            max_tokens=650,
            stream=True
        )

        for chunk in stream:

            if not chunk:
                continue

            message = chunk.get(
                "message",
                {}
            )

            content = message.get(
                "content",
                ""
            )

            if content:

                yield content

    except Exception as e:

        print(
            f"[ERROR] Streaming Ollama : {e}"
        )

        yield reponse_erreur(question) if question else (
            "Une erreur temporaire est survenue lors de la génération de la réponse."
        )

# ============================================================
# TEST DIRECT
# ============================================================

if __name__ == "__main__":

    print("=" * 70)

    print(
        "Chatbot ASTREE RAG v2.0 - OLLAMA"
    )

    print(
        f"   • Modèle : {OLLAMA_MODEL}"
    )

    print(
        "   • Multi-Query Retrieval x3 + RRF Fusion"
    )

    print(
        "   • CrossEncoder Reranker + HyDE + MMR Diversity"
    )

    print(
        "   • Auto-Correction anti-hallucination"
    )

    print(
        "   • Confiance multi-signaux + Meta Filtering"
    )

    print("=" * 70)

    print(
        "\nTape une question ou 'exit' :\n"
    )

    while True:

        q = input(
            "Vous : "
        ).strip()

        if q.lower() in [
            "exit",
            "quit",
            "q"
        ]:
            break

        if not q:
            continue

        t0 = time.time()

        r = generer_reponse(q)

        dt = (
            time.time()
            - t0
        )

        print(
            f"\nAssistant "
            f"[{r['confiance']}% "
            f"| {r['n_sources']} sources "
            f"| {dt:.1f}s "
            f"{'corrigé' if r.get('auto_corrige') else ''}] :"
        )

        print(
            r["reponse"]
        )

        print(
            f"\nQuestion reformulée : "
            f"{r['question_reformulee']}"
        )

        print(
            f"Catégories : "
            f"{r['categories']}"
        )

        if r["tokens"]["total"]:

            print(
                f"Tokens : "
                f"{r['tokens']['total']} "
                f"(in:{r['tokens']['input']} / "
                f"out:{r['tokens']['output']})"
            )

        print()
