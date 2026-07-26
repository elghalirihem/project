\# Chatbot RAG — ASTREE Assurances



POC de chatbot RAG (Retrieval-Augmented Generation) répondant aux questions sur les produits d'assurance ASTREE, à partir du contenu scrapé du site officiel.



\## Architecture



\- \*\*scraper/\*\* — Pipeline Python : scraping, nettoyage, vectorisation, génération RAG (Groq)

\- \*\*backend-api/\*\* — API Node.js/Express, gère les sessions et l'historique

\- \*\*chat-widget/\*\* — Interface React (Vite)



\## Prérequis



\- Python 3.10+ avec pip

\- Node.js 18+

\- Un compte Groq avec une clé API (https://console.groq.com)



\## Installation



\### 1. Service Python (RAG)

```powershell

cd scraper

python -m venv venv

.\\venv\\Scripts\\Activate.ps1

pip install -r requirements.txt

```

Créer un fichier `.env` dans `scraper/` avec :

GROQ\_API\_KEY=votre\_cle\_ici

\### 2. Backend Node.js

```powershell

cd backend-api

npm install

```



\### 3. Frontend React

```powershell

cd chat-widget

npm install

```



\## Lancer l'application



Ouvrir 3 terminaux séparés (⚠️ ne pas utiliser le même terminal pour plusieurs services) :



\*\*Terminal 1 — Service RAG Python\*\*

```powershell

cd scraper

.\\venv\\Scripts\\Activate.ps1

python rag\_api.py

```



\*\*Terminal 2 — Backend Node\*\*

```powershell

cd backend-api

node server.js

```



\*\*Terminal 3 — Frontend React\*\*

```powershell

cd chat-widget

npm run dev

```



Puis ouvrir le navigateur à l'adresse indiquée par le terminal 3 (généralement `http://localhost:5173`).



\## Pipeline de données (à relancer si le corpus change)



```powershell

cd scraper

python scraper.py        # Scraping du site

python nettoyage.py       # Nettoyage + chunking

python vectorisation.py   # Vectorisation + indexation ChromaDB

```



\## Évaluation



```powershell

cd scraper

python evaluation\_rouge.py

```

Résultats dans `evaluation\_resultats.json`. Score ROUGE-1 moyen obtenu : 0.411.



\## Limites connues



\- La mémoire conversationnelle peut occasionnellement citer des sources d'autres produits lors de questions de suivi très génériques.

\- Le plan gratuit Groq limite à 100 000 tokens/jour.

