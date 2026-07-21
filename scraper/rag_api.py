from flask import Flask, request, jsonify
from flask_cors import CORS
from chatbot import generer_reponse

app = Flask(__name__)
CORS(app)

@app.route("/api/rag", methods=["POST"])
def rag():
    data = request.get_json()
    question = data.get("question", "")
    historique = data.get("historique", [])
    if not question:
        return jsonify({"error": "question manquante"}), 400
    resultat = generer_reponse(question, historique=historique)
    return jsonify(resultat)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=False)