# Semaine 1 — Collecte du site ASTREE Assurances

Ce dossier contient les scripts pour **Sprint A** (explorer/lister les pages)
et **Sprint B** (extraire et sauvegarder le texte) de la Semaine 1 du plan
de stage.

## Installation (sur ton PC Windows)

```bash
cd chatbot-rag-scraper
npm install
```

Ça va installer Puppeteer (~300 Mo, inclut un Chromium — patience au premier `npm install`).

## Étape 1 — Sprint A : explorer le site

```bash
npm run crawl
```

Ce script :
- part de `https://www.astree.com.tn`
- suit tous les liens internes du site (max 300 pages, sécurité anti-boucle)
- ignore automatiquement mentions légales, cookies, PDF, images, login
- affiche la progression en direct dans le terminal

**Résultat** dans `output/` :
- `sitemap.json` → liste complète des URLs trouvées, avec titre + nb de mots
- `rapport-crawl.txt` → rapport lisible (nb de pages, nb de mots total)

👉 **Regarde `rapport-crawl.txt` en premier.** C'est ton livrable "Rapport : nb
pages, nb mots" demandé dans le plan. Si tu vois des pages bizarres (login,
espace client, articles en double), ajoute leur motif dans `IGNORE_PATTERNS`
en haut de `crawl.js` et relance.

## Étape 2 — Sprint B : télécharger le contenu texte

```bash
npm run scrape
```

Ce script relit `sitemap.json` et sauvegarde le texte propre de chaque page
dans `output/pages/*.txt` (un fichier par page, avec l'URL en en-tête).

⚠️ **Avant de lancer**, ouvre 2-3 pages du site avec F12 (inspecteur du
navigateur) et vérifie les classes CSS du menu/footer. Ajuste
`SELECTORS_TO_REMOVE` dans `scrape.js` si le menu ou le footer d'ASTREE
utilisent des classes différentes de celles par défaut (`.menu`, `.navbar`,
etc.) — sinon ils vont polluer le texte extrait.

## Vérification finale (checklist Sprint B du plan)

- [ ] `output/sitemap.json` contient la liste complète des pages
- [ ] `output/pages/` contient un `.txt` par page utile
- [ ] Chaque fichier a bien son URL en en-tête
- [ ] Ouvre 3-4 fichiers au hasard : le texte est lisible, pas de menu/footer
      qui traîne, pas de page vide

Une fois cette checklist validée → **Jalon Fin S1 atteint**, on passe à la
Semaine 2 (nettoyage + chunking).
