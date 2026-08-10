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

router.get("/historique/:sessionId", (req, res) => res.json({ historique: getSession(req.params.sessionId).messages }));
router.get("/health", (_req, res) => res.json({ status: "ok" }));

module.exports = router;
