const express = require("express");
const cors = require("cors");
const chatRoutes = require("./routes/chat");

const app = express();
app.use(cors());
app.use(express.json());
app.use("/api", chatRoutes);

const PORT = 3001;
app.listen(PORT, () => {
  console.log(`Backend API démarré sur http://localhost:${PORT}`);
});
