import json
import re

# ── Charger les données ──────────────────
with open("astree_data.json", "r", encoding="utf-8") as f:
    pages = json.load(f)

print(f"Pages chargées : {len(pages)}")

ENTETE_FIXE = "Aller au contenu principal Recherche Recherche Select your language fr Espace clients"

# ── Blocs répétitifs qui polluent les embeddings (on coupe au premier trouvé) ──
BLOCS_A_SUPPRIMER = [
    "Nous sommes là pour vous accompagner à chaque étape",
    "Des Offres Diversifiées pour Mieux Vous Protéger",
    "Nos Espaces ASTREE Solutions Personnalisées pour Tous",
]

def nettoyer_texte(texte):
    texte = texte.replace(ENTETE_FIXE, '')
    positions = [texte.find(b) for b in BLOCS_A_SUPPRIMER if texte.find(b) != -1]
    if positions:
        texte = texte[:min(positions)]
    texte = re.sub(r'\s+', ' ', texte).strip()
    return texte

def decouper_en_chunks(texte, url, titre, taille=280, overlap=50):
    """Découpe le texte en morceaux de ~280 mots avec 50 mots de chevauchement"""
    mots = texte.split()
    if len(mots) < 20:
        return []
    chunks = []
    i = 0
    while i < len(mots):
        morceau = titre + ". " + ' '.join(mots[i:i + taille])
        chunks.append({
            "url": url,
            "titre": titre,
            "texte": morceau
        })
        if i + taille >= len(mots):
            break
        i += taille - overlap
    return chunks

# ── Nettoyer et découper toutes les pages ──
tous_les_chunks = []

for page in pages:
    texte_propre = nettoyer_texte(page["texte"])
    chunks = decouper_en_chunks(texte_propre, page["url"], page["titre"])
    tous_les_chunks.extend(chunks)
    print(f"- {page['titre']} : {len(page['texte'].split())} -> {len(texte_propre.split())} mots -> {len(chunks)} chunk(s)")

print(f"\nTotal de chunks générés : {len(tous_les_chunks)}")

# ── Sauvegarder ──
with open("astree_chunks.json", "w", encoding="utf-8") as f:
    json.dump(tous_les_chunks, f, ensure_ascii=False, indent=2)

print("Sauvegardé dans astree_chunks.json")