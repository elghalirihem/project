import json

with open("astree_chunks.json", "r", encoding="utf-8") as f:
    chunks = json.load(f)

for c in chunks:
    if c["titre"] == "Présentation" and "bourse" in c["texte"].lower():
        print(f"URL: {c['url']}")
        print(f"TEXTE COMPLET ({len(c['texte'])} caractères) :\n")
        print(c["texte"])
        print("\n" + "=" * 80)