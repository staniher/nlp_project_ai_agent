# Ce module gère la récupération du calendrier académique UAC
# ainsi que l'extraction des informations liées aux examens.

from __future__ import annotations  # Cette ligne active les annotations modernes.

from typing import List  # Cette ligne importe le type List.

import requests  # Cette ligne importe les requêtes HTTP.
from bs4 import BeautifulSoup  # Cette ligne importe le parseur HTML.

from app.config import CALENDAR_URL  # Cette ligne importe l'URL du calendrier.
from app.config import REQUEST_TIMEOUT  # Cette ligne importe le délai maximal de requête.
from app.config import USER_AGENT  # Cette ligne importe le User-Agent.
from app.models import CalendarEvent  # Cette ligne importe le modèle d'événement du calendrier.
from app.models import ExamItem  # Cette ligne importe le modèle d'information d'examen.


EXAM_KEYWORDS = [
    "examen",
    "examens",
    "jury",
    "jurys",
    "rattrapage",
    "rattrapages",
    "délibération",
    "deliberation",
    "proclamation",
    "enrôlement",
    "enrolement",
]  # Cette liste contient les mots-clés liés aux examens.


def fetch_calendar_html() -> str:
    # Cette fonction télécharge le HTML du calendrier académique.
    response = requests.get(
        CALENDAR_URL,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return response.text


def _clean_text(text: str) -> str:
    # Cette fonction nettoie légèrement un texte extrait du HTML.
    return " ".join(text.replace("\xa0", " ").split())


def calendar_lookup() -> List[CalendarEvent]:
    # Cette fonction récupère les événements structurés du calendrier académique.
    html = fetch_calendar_html()
    soup = BeautifulSoup(html, "html.parser")

    events: List[CalendarEvent] = []  # Cette ligne prépare la liste finale.

    # Cette ligne cible uniquement les tables du calendrier.
    tables = soup.select("table.table.table-bordered.table-bordered-blue-bottom")

    # Cette boucle parcourt chaque mois du calendrier.
    for table in tables:
        month_title = None

        # Cette ligne récupère le titre du mois dans l'en-tête du tableau.
        month_header = table.select_one("thead h3")
        if month_header:
            month_title = _clean_text(month_header.get_text(" ", strip=True))

        # Cette boucle parcourt les lignes d'événements.
        for row in table.select("tbody tr"):
            cells = row.find_all("td")

            # Cette condition garde seulement les lignes à 2 colonnes.
            if len(cells) != 2:
                continue

            date_label = _clean_text(cells[0].get_text(" ", strip=True))
            details = _clean_text(cells[1].get_text(" ", strip=True))

            # Cette condition ignore les lignes vides.
            if not date_label or not details:
                continue

            # Cette ligne construit un titre lisible.
            if month_title:
                title = f"{month_title} — {date_label}"
            else:
                title = date_label

            events.append(
                CalendarEvent(
                    title=title,
                    date_label=date_label,
                    details=details,
                )
            )

    return events[:120]


def exams_lookup() -> List[ExamItem]:
    # Cette fonction extrait uniquement les éléments liés aux examens depuis le calendrier.
    calendar_events = calendar_lookup()
    exam_items: List[ExamItem] = []

    for event in calendar_events:
        title = (event.title or "").lower()
        details = (event.details or "").lower()
        combined = f"{title} {details}"

        # Cette condition conserve seulement les événements contenant des mots-clés examens.
        if any(keyword in combined for keyword in EXAM_KEYWORDS):
            content_parts = []

            if event.date_label:
                content_parts.append(event.date_label)

            if event.details:
                content_parts.append(event.details)
            elif event.title:
                content_parts.append(event.title)

            exam_items.append(
                ExamItem(
                    content=" | ".join(content_parts),
                    source="calendrier_academique",
                )
            )

    return exam_items[:40]