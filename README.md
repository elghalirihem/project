# Chatbot RAG ASTREE Assurances

Chatbot RAG local qui répond à partir des contenus indexés du site officiel
d'ASTREE Assurances. Il adapte la réponse au français, à l'arabe, à l'anglais
et à la derja tunisienne.

## Architecture

- `scraper/` : préparation des données, index ChromaDB et API RAG Flask.
- `backend-api/` : API Express, sessions de conversation et relais SSE.
- `chat-widget/` : widget React/Vite affiché dans le navigateur.
- `project/` : ancien sous-projet Git ; ce n'est pas le répertoire de travail
  de l'application courante.

## Prérequis

- Python 3.11 ou 3.12
- Node.js 20+
- [Ollama](https://ollama.com/download), avec le modèle configuré :

```powershell
ollama pull mistral:7b-instruct-q4_0
```

Les modèles d'embeddings et de reranking doivent être disponibles dans le
cache local. Pour autoriser leur téléchargement lors de la première
installation, définir `MODEL_LOCAL_FILES_ONLY=false` dans `scraper/.env`.

## Installation

```powershell
cd C:\Users\ghali\Desktop\stage\chatbot-rag-stage
.\.venv\Scripts\Activate.ps1
pip install -r .\scraper\requirements.txt

cd .\backend-api
npm install

cd ..\chat-widget
npm install
```

Copier `scraper/.env.example` vers `scraper/.env`, puis adapter les valeurs si
nécessaire. Après une nouvelle collecte, reconstruire l'index avec
`python reconstruire_index.py` depuis le dossier `scraper`.

## Démarrage local

Ouvrir trois terminaux PowerShell.

```powershell
# Terminal 1 : RAG Flask
cd C:\Users\ghali\Desktop\stage\chatbot-rag-stage
.\.venv\Scripts\Activate.ps1
cd .\scraper
python rag_api.py
```

```powershell
# Terminal 2 : API Express
cd C:\Users\ghali\Desktop\stage\chatbot-rag-stage\backend-api
npm start
```

```powershell
# Terminal 3 : interface React
cd C:\Users\ghali\Desktop\stage\chatbot-rag-stage\chat-widget
npm run dev
```

Ouvrir ensuite `http://localhost:5173`.

Les contrôles de disponibilité sont :

```powershell
Invoke-WebRequest http://localhost:5001/api/health
Invoke-WebRequest http://localhost:3001/api/health
```

## Vérifications

```powershell
cd backend-api
npm test

cd ..
python -m py_compile scraper/chatbot.py scraper/rag_api.py
```

Exemples de questions :

- `Quelles sont les garanties de l'assurance auto ?`
- `What does car insurance cover?`
- `ما هي ضمانات تأمين السيارات؟`
- `شنوة الضمانات متاع تأمين السيارات؟`
- `chneya les garanties mta3 assurance auto?`
