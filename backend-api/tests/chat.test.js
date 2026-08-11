const request = require("supertest");
const app = require("../app");

describe("GET /api/health", () => {
  it("répond 200 avec status ok", async () => {
    const res = await request(app).get("/api/health");
    expect(res.statusCode).toBe(200);
    expect(res.body).toEqual({ status: "ok" });
  });
});

describe("POST /api/chat", () => {
  it("refuse une requête sans message", async () => {
    const res = await request(app).post("/api/chat").send({ sessionId: "test123" });
    expect(res.statusCode).toBe(400);
    expect(res.body.error).toBeDefined();
  });

  it("refuse une requête sans sessionId", async () => {
    const res = await request(app).post("/api/chat").send({ message: "Bonjour" });
    expect(res.statusCode).toBe(400);
    expect(res.body.error).toBeDefined();
  });

  it("refuse un message trop long", async () => {
    const res = await request(app).post("/api/chat").send({ message: "a".repeat(2000), sessionId: "test123" });
    expect(res.statusCode).toBe(400);
    expect(res.body.error).toBeDefined();
  });
});

describe("GET /api/historique/:sessionId", () => {
  it("retourne un historique vide pour une nouvelle session", async () => {
    const res = await request(app).get("/api/historique/nouvelle-session-xyz");
    expect(res.statusCode).toBe(200);
    expect(res.body.historique).toEqual([]);
  });
});