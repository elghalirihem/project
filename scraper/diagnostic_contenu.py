import json
import glob

# Cherche automatiquement le fichier de données scrapées
candidats = glob.glob("*.json") + glob.glob("../data/*.json")
print("Fichiers JSON trouvés :", candidats)

fichier = "astree_data.json"  # adapte si le nom réel est différent

with open(fichier, "r", encoding="utf-8") as f:
    data = json.load(f)

print(f"\nType de données : {type(data)}")
if isinstance(data, list):
    print(f"Nombre de pages/entrées : {len(data)}")
    print(f"Clés d'une entrée exemple : {list(data[0].keys())}")

mots_cles = ["bourse", "cotée", "Banque de Tunisie", "groupe BT", "simulateur", "Prévoyance"]

for entry in data:
    texte = json.dumps(entry, ensure_ascii=False)
    for mot in mots_cles:
        if mot.lower() in texte.lower():
            titre = entry.get("titre", entry.get("title", "?"))
            url = entry.get("url", "?")
            print(f"\n[TROUVÉ: '{mot}'] page={titre} | url={url}")