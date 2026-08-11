const app = require("./app");

const PORT = Number(process.env.PORT) || 3001;
app.listen(PORT, () => {
  console.log(`Backend API démarré sur http://localhost:${PORT}`);
});