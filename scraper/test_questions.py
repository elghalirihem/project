import json
from chatbot import generer_reponse

QUESTIONS = [
    "Quelles sont les garanties de l'assurance habitation ?",
    "Comment déclarer un sinistre auto ?",
    "Quelles sont les garanties de l'assurance voyage ?",
    "Comment fonctionne l'épargne retraite ?",
    "Qu'est-ce que la garantie prêt ?",
    "Quelles sont les assurances pour les enfants scolarisés ?",
    "Comment protéger mon bateau ?",
    "Qu'est-ce que la prévoyance chez Astree ?",
    "Comment fonctionne l'assurance accidents de la vie ?",
    "Où sont vos agences ?",
    "Comment vous contacter ?",
    "Quelle est la capitale de la France ?",  # question hors sujet, doit refuser
    "Quels sont les chiffres clés d'Astree ?",
    "Qui dirige Astree Assurances ?",
    "Comment épargner pour l'avenir de mes enfants ?",
    "Que couvre l'assurance automobile ?",
    "Comment faire une réclamation ?",
    "Astree propose-t-elle des offres pour les entreprises ?",
    "Quelles sont les questions fréquentes (FAQ) ?",
    "Comment fonctionne l'assurance scolaire individuelle ?",
]

resultats = []
for i, q in enumerate(QUESTIONS, 1):
    print(f"[{i}/{len(QUESTIONS)}] {q}")
    r = generer_reponse(q)
    resultats.append({
        "question": q,
        "reponse": r["reponse"],
        "sources": r["sources"]
    })
    print(f"  -> {r['reponse'][:100]}...\n")

with open("test_resultats.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=2)

print(f"\n{len(resultats)} questions testées, résultats sauvegardés dans test_resultats.json")