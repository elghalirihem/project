const express = require("express");
const fetch = require("node-fetch");
const router = express.Router();

const sessions = new Map();
const MAX_MESSAGE_LENGTH = 1_500;
const MAX_HISTORY_MESSAGES = 10;
const SESSION_TTL_MS = 24 * 60 * 60 * 1000;
const RAG_API_URL = process.env.RAG_API_URL || "http://localhost:5001";

function getSession(sessionId) {
  const session = sessions.get(sessionId);
  if (!session || Date.now() - session.updatedAt > SESSION_TTL_MS) {
    const freshSession = { messages: [], updatedAt: Date.now() };
    sessions.set(sessionId, freshSession);
    return freshSession;
  }
  session.updatedAt = Date.now();
  return session;
}

function validateRequest(body) {
  const { message, sessionId } = body || {};
  if (typeof message !== "string" || !message.trim() || typeof sessionId !== "string" || !sessionId.trim()) return "message et sessionId requis";
  if (message.trim().length > MAX_MESSAGE_LENGTH || sessionId.length > 200) return "message ou sessionId trop long";
  return null;
}

async function requestRag(path, payload) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 45_000);
  try {
    const response = await fetch(`${RAG_API_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal
    });
    if (!response.ok) throw new Error(`Service RAG indisponible (${response.status})`);
    return response;
  } finally {
    clearTimeout(timeout);
  }
}

function appendConversation(session, question, answer) {
  session.messages.push({ role: "user", content: question }, { role: "assistant", content: answer });
  session.messages = session.messages.slice(-MAX_HISTORY_MESSAGES);
  session.updatedAt = Date.now();
}

/**
 * @swagger
 * /api/chat:
 *   post:
 *     summary: Envoyer une question au chatbot
 *     tags: [Chat]
 *     requestBody:
 *       required: true
 *       content:
 *         application/json:
 *           schema:
 *             type: object
 *             required: [message, sessionId]
 *             properties:
 *               message:
 *                 type: string
 *                 example: Quelles sont les garanties de la Multirisque Habitation ?
 *               sessionId:
 *                 type: string
 *                 example: abc123
 *     responses:
 *       200:
 *         description: Réponse générée par le chatbot
 *         content:
 *           application/json:
 *             schema:
 *               type: object
 *               properties:
 *                 reponse:
 *                   type: string
 *                 sources:
 *                   type: array
 *                   items:
 *                     type: string
 *       400:
 *         description: message ou sessionId manquant/invalide
 *       502:
 *         description: Service RAG indisponible
 */
router.post("/chat", async (req, res) => {
  const validationError = validateRequest(req.body);
  if (validationError) return res.status(400).json({ error: validationError });
  const { message, sessionId } = req.body;
  const session = getSession(sessionId);

  try {
    const response = await requestRag("/api/rag", { question: message.trim(), historique: session.messages });
    const data = await response.json();
    if (data.error) return res.status(502).json({ error: data.error });
    appendConversation(session, message.trim(), data.reponse);
    res.json({ reponse: data.reponse, sources: data.sources });
  } catch (err) {
    console.error("Erreur RAG:", err.message);
    res.status(502).json({ error: "Le service de reponse est temporairement indisponible." });
  }
});

/**
 * @swagger
 * /api/chat/stream:
 *   post:
 *     summary: Envoyer une question au chatbot avec réponse en streaming (Server-Sent Events)
 *     tags: [Chat]
 *     requestBody:
 *       required: true
 *       content:
 *         application/json:
 *           schema:
 *             type: object
 *             required: [message, sessionId]
 *             properties:
 *               message:
 *                 type: string
 *               sessionId:
 *                 type: string
 *     responses:
 *       200:
 *         description: Flux SSE (text/event-stream) contenant les morceaux de réponse
 *       400:
 *         description: message ou sessionId manquant/invalide
 */
router.post("/chat/stream", async (req, res) => {
  const validationError = validateRequest(req.body);
  if (validationError) return res.status(400).json({ error: validationError });
  const { message, sessionId } = req.body;
  const session = getSession(sessionId);

  res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
  res.setHeader("Cache-Control", "no-cache, no-transform");
  res.setHeader("Connection", "keep-alive");
  res.flushHeaders();

  try {
    const response = await requestRag("/api/rag/stream", { question: message.trim(), historique: session.messages });
    let answer = "";
    let buffer = "";
    for await (const chunk of response.body) {
      const text = chunk.toString("utf-8");
      res.write(text);
      buffer += text;
      const events = buffer.split("\n\n");
      buffer = events.pop();
      for (const event of events) {
        if (!event.startsWith("data: ")) continue;
        try {
          const payload = JSON.parse(event.slice(6));
          if (payload.type === "chunk") answer += payload.content;
        } catch (_) { /* Event incomplet ou invalide : il est ignore. */ }
      }
    }
    appendConversation(session, message.trim(), answer);
  } catch (err) {
    console.error("Erreur RAG streaming:", err.message);
    res.write(`data: ${JSON.stringify({ type: "error", error: "Le service de reponse est temporairement indisponible." })}\n\n`);
  }
  res.end();
});

/**
 * @swagger
 * /api/historique/{sessionId}:
 *   get:
 *     summary: Récupérer l'historique d'une session de conversation
 *     tags: [Historique]
 *     parameters:
 *       - in: path
 *         name: sessionId
 *         required: true
 *         schema:
 *           type: string
 *     responses:
 *       200:
 *         description: Liste des messages de la session
 *         content:
 *           application/json:
 *             schema:
 *               type: object
 *               properties:
 *                 historique:
 *                   type: array
 *                   items:
 *                     type: object
 *                     properties:
 *                       role:
 *                         type: string
 *                       content:
 *                         type: string
 */
router.get("/historique/:sessionId", (req, res) => res.json({ historique: getSession(req.params.sessionId).messages }));

/**
 * @swagger
 * /api/health:
 *   get:
 *     summary: Vérifier que l'API est en ligne
 *     tags: [Santé]
 *     responses:
 *       200:
 *         description: Le service fonctionne
 */
router.get("/health", (_req, res) => res.json({ status: "ok" }));

module.exports = router;