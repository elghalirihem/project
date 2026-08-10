import json
import matplotlib.pyplot as plt

with open("evaluation_resultats.json", "r", encoding="utf-8") as f:
    data = json.load(f)

details = data["details"]

# ── Graphique 1 : distribution des scores ROUGE-1 ──
scores = [r["rouge1_f1"] for r in details]
plt.figure(figsize=(10, 6))
plt.bar(range(1, len(scores) + 1), scores, color="#2E86AB")
plt.axhline(y=data["moyenne_rouge1"], color="red", linestyle="--", label=f"Moyenne : {data['moyenne_rouge1']:.3f}")
plt.xlabel("Question (numéro)")
plt.ylabel("Score ROUGE-1")
plt.title("Score ROUGE-1 par question - Chatbot Astrée Assurances")
plt.legend()
plt.tight_layout()
plt.savefig("rapport_scores_rouge.png", dpi=150)
print("Graphique sauvegardé : rapport_scores_rouge.png")

# ── Résumé texte ──
resultats_tries = sorted(details, key=lambda x: x["rouge1_f1"])

resume = []
resume.append("=" * 60)
resume.append("RAPPORT D'EVALUATION - CHATBOT ASTREE ASSURANCES")
resume.append("=" * 60)
resume.append(f"\nQuestions évaluées : {data['nb_questions_reussies']}/{data['nb_questions_total']}")
resume.append(f"Score ROUGE-1 moyen : {data['moyenne_rouge1']:.3f}")
resume.append(f"Score ROUGE-L moyen : {data['moyenne_rougeL']:.3f}")

resume.append("\n--- TOP 10 DES QUESTIONS LES PLUS FAIBLES ---\n")
for i, r in enumerate(resultats_tries[:10], 1):
    resume.append(f"{i}. [{r['rouge1_f1']}] {r['question']}")
    resume.append(f"   Attendu : {r['reponse_ideale'][:120]}")
    resume.append(f"   Généré  : {r['reponse_generee'][:120]}")
    resume.append("")

texte_final = "\n".join(resume)
print(texte_final)

with open("rapport_evaluation.txt", "w", encoding="utf-8") as f:
    f.write(texte_final)

print("\nRésumé texte sauvegardé : rapport_evaluation.txt")