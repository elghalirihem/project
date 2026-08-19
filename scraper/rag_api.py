import json
import os

from flask import Flask, Response, jsonify, request
from flask_cors import CORS

from chatbot import (
    est_question_pertinente,
    generer_reponse,
    generer_reponse_stream,
    preparer_requete,
    reponse_erreur,
    reponse_hors_sujet,
)

app = Flask(__name__)
allowed_origins = [origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")]
CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

MAX_QUESTION_LENGTH = 1_500
MAX_HISTORY_MESSAGES = 10


def lire_requete():
    data = request.get_json(silent=True) or {}
    question = data.get("question", "")
    historique = data.get("historique", [])
    if not isinstance(question, str) or not question.strip():
        return None, None, (jsonify({"error": "question manquante"}), 400)
    if len(question.strip()) > MAX_QUESTION_LENGTH:
        return None, None, (jsonify({"error": "question trop longue"}), 400)
    if not isinstance(historique, list):
        return None, None, (jsonify({"error": "historique invalide"}), 400)

    historique_valide = [
        {"role": item["role"], "content": item["content"]}
        for item in historique[-MAX_HISTORY_MESSAGES:]
        if isinstance(item, dict)
        and item.get("role") in ("user", "assistant")
        and isinstance(item.get("content"), str)
    ]
    return question.strip(), historique_valide, None


@app.route("/api/rag", methods=["POST"])
def rag():
    question, historique, erreur = lire_requete()
    if erreur:
        return erreur
    try:
        return jsonify(generer_reponse(question, historique=historique))
    except Exception as exc:
        app.logger.exception("Erreur de generation RAG: %s", exc)
        return jsonify({"error": reponse_erreur(question)}), 503


@app.route("/api/rag/stream", methods=["POST"])
def rag_stream():
    question, historique, erreur = lire_requete()
    if erreur:
        return erreur

    # Le flux doit suivre les mêmes règles que l'endpoint non streaming,
    # y compris la réponse localisée pour les questions hors sujet.
    if not est_question_pertinente(question):
        def generer_hors_sujet():
            yield f"data: {json.dumps({'type': 'sources', 'sources': []})}\n\n"
            yield f"data: {json.dumps({'type': 'chunk', 'content': reponse_hors_sujet(question)})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        return Response(generer_hors_sujet(), mimetype="text/event-stream")

    try:
        messages, sources, _passages, _question_reformulee, _categories = preparer_requete(
            question, historique=historique
        )
    except Exception as exc:
        app.logger.exception("Erreur de preparation RAG: %s", exc)
        return jsonify({"error": reponse_erreur(question)}), 503

    def generer():
        try:
            urls_sources = [source["url"] for source in sources]
            yield f"data: {json.dumps({'type': 'sources', 'sources': urls_sources})}\n\n"
            for morceau in generer_reponse_stream(messages, question=question):
                yield f"data: {json.dumps({'type': 'chunk', 'content': morceau})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as exc:
            app.logger.exception("Erreur de streaming RAG: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'error': reponse_erreur(question)})}\n\n"

    return Response(generer(), mimetype="text/event-stream")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("RAG_PORT", "5001")), debug=False)
