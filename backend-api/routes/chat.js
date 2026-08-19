const express = require("express");
const router = express.Router();

const { getSession, appendConversation } = require("../services/sessionService");
const { requestRag } = require("../services/ragService");
const { validateRequest } = require("../services/validation");
const { temporaryError } = require("../services/language");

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
    if (data.error || typeof data.reponse !== "string" || !data.reponse.trim()) {
      return res.status(502).json({ error: data.error || temporaryError(message) });
    }
    appendConversation(session, message.trim(), data.reponse);
    res.json({ reponse: data.reponse, sources: data.sources });
  } catch (err) {
    console.error("Erreur RAG:", err.message);
    res.status(502).json({ error: temporaryError(message) });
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

  let response;
  try {
    response = await requestRag("/api/rag/stream", { question: message.trim(), historique: session.messages });
  } catch (err) {
    console.error("Erreur RAG streaming:", err.message);
    return res.status(502).json({ error: temporaryError(message) });
  }

  res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
  res.setHeader("Cache-Control", "no-cache, no-transform");
  res.setHeader("Connection", "keep-alive");
  res.setHeader("X-Accel-Buffering", "no");
  res.flushHeaders();

  let answer = "";
  let buffer = "";
  let receivedError = false;
  try {
    for await (const chunk of response.body) {
      const text = chunk.toString("utf8");
      res.write(text);
      buffer += text;
      const events = buffer.split("\n\n");
      buffer = events.pop();

      for (const event of events) {
        if (!event.startsWith("data: ")) continue;
        try {
          const payload = JSON.parse(event.slice(6));
          if (payload.type === "chunk" && typeof payload.content === "string") answer += payload.content;
          if (payload.type === "error") receivedError = true;
        } catch (_error) {
          // Un événement SSE invalide ne doit pas faire tomber le flux entier.
        }
      }
    }
    if (!receivedError && answer.trim()) appendConversation(session, message.trim(), answer);
    if (!receivedError && !answer.trim()) {
      res.write(`data: ${JSON.stringify({ type: "error", error: temporaryError(message) })}\n\n`);
    }
  } catch (err) {
    console.error("Erreur pendant le flux RAG:", err.message);
    res.write(`data: ${JSON.stringify({ type: "error", error: temporaryError(message) })}\n\n`);
  } finally {
    res.end();
  }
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
