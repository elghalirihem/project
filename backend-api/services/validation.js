const MAX_MESSAGE_LENGTH = 1_500;

function validateRequest(body) {
  const { message, sessionId } = body || {};
  if (typeof message !== "string" || !message.trim() || typeof sessionId !== "string" || !sessionId.trim()) return "message et sessionId requis";
  if (message.trim().length > MAX_MESSAGE_LENGTH || sessionId.length > 200) return "message ou sessionId trop long";
  return null;
}

module.exports = { validateRequest };