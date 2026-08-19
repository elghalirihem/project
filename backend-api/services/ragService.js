const fetch = require("node-fetch");

const RAG_API_URL = process.env.RAG_API_URL || "http://localhost:5001";

async function requestRag(path, payload) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 240_000);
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

module.exports = { requestRag };
