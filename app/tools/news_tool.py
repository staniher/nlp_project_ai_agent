# Ce module gère la récupération des annonces et actualités UAC.

from __future__ import annotations  # Cette ligne active les annotations modernes.

from urllib.parse import urljoin  # Cette ligne permet de construire des URLs absolues.

import requests  # Cette ligne importe les requêtes HTTP.
from bs4 import BeautifulSoup  # Cette ligne importe le parseur HTML.

from app.config import NEWS_BASE_URL  # Cette ligne importe l'URL de base des actualités.
from app.config import REQUEST_TIMEOUT  # Cette ligne importe le délai maximal de requête.
from app.config import USER_AGENT  # Cette ligne importe le User-Agent configuré.
from app.models import NewsItem  # Cette ligne importe le modèle d'annonce.


def _clean_text(text: str) -> str:
    # Cette fonction nettoie un texte extrait du HTML.
    return " ".join(text.replace("\xa0", " ").split())


def _fetch_html(url: str) -> str:
    # Cette fonction télécharge le HTML d'une page.
    response = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return response.text


def _extract_news_links_from_home(html: str) -> list[str]:
    # Cette fonction extrait les liens récents des annonces depuis les blocs latéraux.
    soup = BeautifulSoup(html, "html.parser")

    urls: list[str] = []
    seen: set[str] = set()

    # Cette boucle cible les blocs "Nouvelles Recentes".
    for block in soup.select("div.recent-content-item"):
        anchor = block.select_one("div.recent-text h4 a[href]")
        if anchor is None:
            continue

        href = anchor.get("href", "").strip()
        if "lecture?uacnews=" not in href:
            continue

        absolute_url = urljoin(f"{NEWS_BASE_URL}/", href)

        if absolute_url in seen:
            continue

        seen.add(absolute_url)
        urls.append(absolute_url)

    # Cette sécurité de secours parcourt tous les liens si les blocs récents sont absents.
    if not urls:
        for anchor in soup.find_all("a", href=True):
            href = anchor.get("href", "").strip()
            if "lecture?uacnews=" not in href:
                continue

            absolute_url = urljoin(f"{NEWS_BASE_URL}/", href)

            if absolute_url in seen:
                continue

            seen.add(absolute_url)
            urls.append(absolute_url)

    return urls[:8]


def _extract_article_title(article_soup: BeautifulSoup) -> str | None:
    # Cette fonction extrait le vrai titre principal d'un article.
    candidates = [
        article_soup.select_one("div.news-details-content div.single-latest-text h3"),
        article_soup.select_one("div.single-latest-text h3"),
        article_soup.select_one("h1"),
        article_soup.select_one("h2"),
        article_soup.select_one("h3"),
    ]

    for candidate in candidates:
        if candidate is None:
            continue

        text = _clean_text(candidate.get_text(" ", strip=True))
        if not text:
            continue

        # Cette condition évite les faux titres génériques.
        if text.upper() == "LIRE L'ARTICLE EN DETAIL":
            continue
        if text.lower() == "uac online":
            continue
        if len(text) < 8:
            continue

        return text

    return None


def _extract_article_date(article_soup: BeautifulSoup) -> str | None:
    # Cette fonction extrait la date visible de l'article.
    for span in article_soup.select("div.single-item-comment-view span"):
        text = _clean_text(span.get_text(" ", strip=True))
        if not text:
            continue

        lower = text.lower()
        if any(month in lower for month in [
            "jan", "fév", "fev", "mars", "avr", "mai", "juin",
            "juil", "août", "aout", "sep", "oct", "nov", "déc", "dec"
        ]):
            return text

    return None


def _extract_article_excerpt(article_soup: BeautifulSoup) -> str | None:
    # Cette fonction extrait un petit résumé utile depuis le corps de l'article.
    paragraphs = article_soup.select("div.single-latest-text p")

    cleaned_paragraphs: list[str] = []

    for paragraph in paragraphs:
        text = _clean_text(paragraph.get_text(" ", strip=True))
        if not text:
            continue

        # Cette condition ignore les paragraphes trop courts et trop pauvres.
        if len(text) < 25:
            continue

        cleaned_paragraphs.append(text)

    if not cleaned_paragraphs:
        return None

    # Cette ligne prend les deux premiers paragraphes utiles au maximum.
    excerpt = " ".join(cleaned_paragraphs[:2])

    # Cette condition évite un résumé trop long.
    if len(excerpt) > 280:
        excerpt = excerpt[:277] + "..."

    return excerpt


def _parse_article(url: str) -> NewsItem:
    # Cette fonction télécharge et parse une page d'article individuelle.
    html = _fetch_html(url)
    soup = BeautifulSoup(html, "html.parser")

    title = _extract_article_title(soup)
    date_label = _extract_article_date(soup)
    excerpt = _extract_article_excerpt(soup)

    # Cette ligne fournit un titre de secours si nécessaire.
    if not title:
        title = f"Annonce UAC ({url.split('uacnews=')[-1]})"

    return NewsItem(
        title=title,
        url=url,
        excerpt=excerpt,
        date_label=date_label,
    )


def announcements_lookup() -> list[NewsItem]:
    # Cette fonction récupère les dernières annonces UAC avec leurs vrais titres.
    home_html = _fetch_html(NEWS_BASE_URL)
    news_urls = _extract_news_links_from_home(home_html)

    news_items: list[NewsItem] = []

    for url in news_urls:
        try:
            news_items.append(_parse_article(url))
        except Exception:
            news_items.append(
                NewsItem(
                    title=f"Annonce UAC ({url.split('uacnews=')[-1]})",
                    url=url,
                    excerpt=None,
                    date_label=None,
                )
            )

    return news_items[:8]