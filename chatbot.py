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