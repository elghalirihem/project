const express = require("express");
const cors = require("cors");
const chatRoutes = require("./routes/chat");
const swaggerUi = require("swagger-ui-express");
const swaggerSpec = require("./swagger");
const app = express();
const allowedOrigins = (process.env.ALLOWED_ORIGINS || "http://localhost:5173")
  .split(",").map((origin) => origin.trim()).filter(Boolean);
app.use(cors({ origin: allowedOrigins }));
app.use(express.json({ limit: "20kb" }));
app.use("/api", chatRoutes);
app.use("/api-docs", swaggerUi.serve, swaggerUi.setup(swaggerSpec));
const PORT = Number(process.env.PORT) || 3001;
app.listen(PORT, () => {
  console.log(`Backend API démarré sur http://localhost:${PORT}`);
});