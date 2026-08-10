import json
import time
import os
from rouge_score import rouge_scorer
from chatbot import generer_reponse

FICHIER_RESULTATS = "evaluation_resultats.json"

with open("questions_reference.json", "r", encoding="utf-8") as f:
    questions_ref = json.load(f)

scorer = rouge_scorer.RougeScorer(['rouge1', 'rouge2', 'rougeL'], use_stemmer=False)

# NOUVEAU : on recharge les résultats déjà obtenus lors d'un run précédent
if os.path.exists(FICHIER_RESULTATS):
    with open(FICHIER_RESULTATS, "r", encoding="utf-8") as f:
        data_existante = json.load(f)
    resultats = data_existante.get("details", [])
    print(f"Reprise : {len(resultats)} question(s) déjà évaluée(s), on continue.\n")
else:
    resultats = []

# NOUVEAU : ensemble des questions déjà faites, pour les sauter
questions_deja_faites = {r["question"] for r in resultats}

print(f"Évaluation de {len(questions_ref)} questions...\n")

quota_atteint = False  # NOUVEAU : pour savoir si on doit arrêter proprement

for i, item in enumerate(questions_ref, 1):
    question = item["question"]
    reponse_ideale = item["reponse_ideale"]

    # NOUVEAU : on saute les questions déjà réussies dans un run précédent
    if question in questions_deja_faites:
        print(f"[{i}/{len(questions_ref)}] {question}")
        print(f"   Déjà fait, on saute.\n")
        continue

    print(f"[{i}/{len(questions_ref)}] {question}")

    # Réessaie jusqu'à 3 fois en cas de coupure réseau
    resultat = None
    for tentative in range(3):
        try:
            resultat = generer_reponse(question)
            break
        except Exception as e:
            # NOUVEAU : si c'est le quota journalier Groq, inutile de réessayer,
            # on arrête tout de suite proprement au lieu de boucler 3 fois pour rien
            if "rate_limit_exceeded" in str(e) or "tokens per day" in str(e):
                print(f"   Quota journalier Groq atteint. Arrêt du script pour aujourd'hui.")
                quota_atteint = True
                break
            print(f"   Erreur ({e}), nouvelle tentative dans 5s...")
            time.sleep(5)

    if quota_atteint:
        break  # NOUVEAU : on sort de la boucle principale, pas juste des tentatives

    if resultat is None:
        print(f"   ÉCHEC après 3 tentatives, question ignorée.\n")
        continue

    reponse_generee = resultat["reponse"]
    scores = scorer.score(reponse_ideale, reponse_generee)
    resultats.append({
        "question": question,
        "reponse_ideale": reponse_ideale,
        "reponse_generee": reponse_generee,
        "rouge1_f1": round(scores['rouge1'].fmeasure, 3),
        "rouge2_f1": round(scores['rouge2'].fmeasure, 3),
        "rougeL_f1": round(scores['rougeL'].fmeasure, 3),
        "sources": resultat["sources"]
    })
    print(f"   ROUGE-1: {scores['rouge1'].fmeasure:.3f} | ROUGE-L: {scores['rougeL'].fmeasure:.3f}\n")

    # Sauvegarde au fur et à mesure (au cas où ça replante)
    with open(FICHIER_RESULTATS, "w", encoding="utf-8") as f:
        json.dump({"details": resultats}, f, ensure_ascii=False, indent=2)

# ── Statistiques finales ──
if resultats:
    moyenne_rouge1 = sum(r["rouge1_f1"] for r in resultats) / len(resultats)
    moyenne_rougeL = sum(r["rougeL_f1"] for r in resultats) / len(resultats)

    print("=" * 50)
    print(f"Questions réussies : {len(resultats)}/{len(questions_ref)}")
    print(f"Score ROUGE-1 moyen : {moyenne_rouge1:.3f}")
    print(f"Score ROUGE-L moyen : {moyenne_rougeL:.3f}")
    if quota_atteint:
        print(f"⚠ Script arrêté avant la fin (quota Groq atteint). Relance-le plus tard pour continuer.")
    print("=" * 50)

    resultats_tries = sorted(resultats, key=lambda x: x["rouge1_f1"])
    print("\n10 questions avec le score ROUGE-1 le plus faible :")
    for r in resultats_tries[:10]:
        print(f"\n  - [{r['rouge1_f1']}] {r['question']}")
        print(f"    Attendu : {r['reponse_ideale'][:150]}")
        print(f"    Généré  : {r['reponse_generee'][:150]}")

    rapport = {
        "moyenne_rouge1": round(moyenne_rouge1, 3),
        "moyenne_rougeL": round(moyenne_rougeL, 3),
        "nb_questions_reussies": len(resultats),
        "nb_questions_total": len(questions_ref),
        "details": resultats
    }
    with open(FICHIER_RESULTATS, "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2)

    print("\nRésultats sauvegardés dans evaluation_resultats.json")