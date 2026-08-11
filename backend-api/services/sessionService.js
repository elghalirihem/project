const sessions = new Map();
const MAX_HISTORY_MESSAGES = 10;
const SESSION_TTL_MS = 24 * 60 * 60 * 1000;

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

function appendConversation(session, question, answer) {
  session.messages.push({ role: "user", content: question }, { role: "assistant", content: answer });
  session.messages = session.messages.slice(-MAX_HISTORY_MESSAGES);
  session.updatedAt = Date.now();
}

module.exports = { getSession, appendConversation };