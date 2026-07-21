import json

with open("astree_data.json", "r", encoding="utf-8") as f:
    pages = json.load(f)

print(f"Nombre total de pages : {len(pages)}\n")

for p in pages:
    nb_mots = len(p["texte"].split())
    print(f"- {p['url']}")
    print(f"  Titre : {p['titre']}")
    print(f"  Nombre de mots : {nb_mots}")
    print(f"  Aperçu : {p['texte'][:150]}...\n")