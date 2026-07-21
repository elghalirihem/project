const express = require("express");
const fetch = require("node-fetch");
const router = express.Router();

const historiques = {};

router.post("/chat", async (req, res) => {
  const { message, sessionId } = req.body;
  if (!message || !sessionId) {
    return res.status(400).json({ error: "message et sessionId requis" });
  }
  if (!historiques[sessionId]) historiques[sessionId] = [];

  try {
    const response = await fetch("http://localhost:5001/api/rag", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: message,
        historique: historiques[sessionId].slice(-10)
      })
    });
    const data = await response.json();
    if (data.error) return res.status(500).json({ error: data.error });

    historiques[sessionId].push({ role: "user", content: message });
    historiques[sessionId].push({ role: "assistant", content: data.reponse });

    res.json({ reponse: data.reponse, sources: data.sources });
  } catch (err) {
    console.error(err);
    res.status(500).json({ error: "Erreur de communication avec le service Python" });
  }
});

router.get("/historique/:sessionId", (req, res) => {
  res.json({ historique: historiques[req.params.sessionId] || [] });
});

module.exports = router;