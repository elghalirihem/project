import requests
from bs4 import BeautifulSoup
import json
import time

# Liste des pages à scraper, basée sur le menu du site
URLS = [
    "https://www.astree.com.tn/fr/astree/presentation",
    "https://www.astree.com.tn/fr/astree/gouvernance",
    "https://www.astree.com.tn/fr/astree/chiffres-cles",
    "https://www.astree.com.tn/fr/particulier/habitation",
    "https://www.astree.com.tn/fr/particulier/automobile",
    "https://www.astree.com.tn/fr/particulier/bateau",
    "https://www.astree.com.tn/fr/particulier/voyage",
    "https://www.astree.com.tn/fr/particulier/prevoyance",
    "https://www.astree.com.tn/fr/particulier/epargne",
    "https://www.astree.com.tn/fr/particulier/garantie-pret",
    "https://www.astree.com.tn/fr/particulier/avenir-de-mes-enfants",
    "https://www.astree.com.tn/fr/particulier/prevoyance-epargne-retraite",
    "https://www.astree.com.tn/fr/particulier/assurances-individuelles-scolaire",
    "https://www.astree.com.tn/fr/particulier/assurances-individuelles-accidents",
    "https://www.astree.com.tn/fr/particulier/garanties-des-accidents-de-la-vie",
    "https://www.astree.com.tn/fr/faq",
    "https://www.astree.com.tn/fr/contact",
    "https://www.astree.com.tn/fr/agences",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
}

def scraper_page(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        titre = soup.find("h1")
        titre_texte = titre.get_text(strip=True) if titre else ""

        # On récupère tout le texte visible de la page
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        texte = soup.get_text(separator=" ", strip=True)

        return {"url": url, "titre": titre_texte, "texte": texte}
    except Exception as e:
        print(f"Erreur sur {url} : {e}")
        return None

# ── Lancer le scraping ──
resultats = []
for url in URLS:
    print(f"Scraping : {url}")
    page = scraper_page(url)
    if page:
        resultats.append(page)
    time.sleep(1.5)  # pour ne pas surcharger le serveur

# ── Sauvegarder dans un fichier JSON ──
with open("astree_data.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=2)

print(f"\nTerminé ! {len(resultats)} pages sauvegardées dans astree_data.json")