# Ce module gère la récupération et le filtrage des horaires UAC par promotion.

from __future__ import annotations  # Cette ligne active les annotations modernes.

import re  # Cette ligne importe les expressions régulières.
from datetime import datetime  # Cette ligne importe la gestion des dates.
from datetime import timedelta  # Cette ligne importe les décalages de dates.

import requests  # Cette ligne importe les requêtes HTTP.
from bs4 import BeautifulSoup  # Cette ligne importe le parseur HTML.

from app.config import REQUEST_TIMEOUT  # Cette ligne importe le délai maximal de requête.
from app.config import SCHEDULE_URL  # Cette ligne importe l'URL des horaires.
from app.config import USER_AGENT  # Cette ligne importe le User-Agent configuré.
from app.models import ScheduleEntry  # Cette ligne importe le modèle d'entrée d'horaire.


# Cette table gère les promotions dont la valeur HTML réelle diffère du libellé courant.
PROMOTION_ALIASES = {
    "L1GAP": "L1DC_GAP",
    "L2GAP": "L2DC_GAP",
    "L3GAP": "L3GAP",
    "M1GAP": "M1DC_GAP",
}


# Cette table convertit les mois français en numéros.
MONTHS_FR = {
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
}


def normalize_promotion(promotion: str) -> str:
    # Cette fonction normalise une promotion utilisateur vers la valeur attendue par le site UAC.
    promo = promotion.strip().upper()
    return PROMOTION_ALIASES.get(promo, promo)


def _fetch_schedule_html(promotion: str) -> str:
    # Cette fonction envoie la requête POST vers la page horaire UAC.
    normalized_promotion = normalize_promotion(promotion)

    response = requests.post(
        SCHEDULE_URL,
        data={"promotion": normalized_promotion},
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return response.text


def _parse_french_date_to_iso(date_label: str) -> str | None:
    # Cette fonction convertit une date française du type "Jeudi le 19 Mars 2026" en format ISO.
    cleaned = date_label.strip().lower()
    cleaned = cleaned.replace("1er", "1")
    cleaned = cleaned.replace("é", "e").replace("è", "e").replace("ê", "e")
    cleaned = cleaned.replace("à", "a").replace("ù", "u").replace("û", "u")
    cleaned = cleaned.replace("î", "i").replace("ï", "i").replace("ô", "o").replace("ç", "c")

    match = re.search(r"(\d{1,2})\s+([a-z]+)\s+(\d{4})", cleaned)
    if not match:
        return None

    day = int(match.group(1))
    month_name = match.group(2)
    year = int(match.group(3))

    month = MONTHS_FR.get(month_name)
    if month is None:
        return None

    try:
        return datetime(year, month, day).date().isoformat()
    except ValueError:
        return None


def _extract_entries_from_html(html: str) -> list[ScheduleEntry]:
    # Cette fonction extrait les lignes d'horaire depuis le HTML de la page UAC.
    soup = BeautifulSoup(html, "html.parser")
    blocks = soup.select("div.duration-text")

    entries: list[ScheduleEntry] = []

    for block in blocks:
        text_container = block.select_one("div.text")
        if text_container is None:
            continue

        # Cette ligne récupère les lignes textuelles utiles du bloc.
        lines = [
            line.strip()
            for line in text_container.get_text("\n", strip=True).splitlines()
            if line.strip()
        ]

        if len(lines) < 2:
            continue

        date_label = lines[0]
        course = ""
        auditorium = "à préciser"

        for line in lines[1:]:
            if line.lower().startswith("cours :"):
                course = line.split(":", 1)[1].strip()
            elif line.lower().startswith("auditoire :"):
                auditorium = line.split(":", 1)[1].strip()

        if not course:
            continue

        entries.append(
            ScheduleEntry(
                date_label=date_label,
                date_iso=_parse_french_date_to_iso(date_label),
                course=course,
                auditorium=auditorium or "à préciser",
            )
        )

    return entries


def _filter_entries(entries: list[ScheduleEntry], query_text: str) -> list[ScheduleEntry]:
    # Cette fonction filtre les horaires selon la demande utilisateur.
    text = query_text.lower().strip()
    today = datetime.now().date()

    # Cette branche renvoie seulement demain.
    if "demain" in text:
        target = (today + timedelta(days=1)).isoformat()
        return [entry for entry in entries if entry.date_iso == target]

    # Cette branche renvoie seulement aujourd'hui.
    if "aujourd" in text:
        target = today.isoformat()
        return [entry for entry in entries if entry.date_iso == target]

    # Cette branche renvoie la semaine en cours si possible.
    if "cette semaine" in text or "semaine" in text:
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)

        filtered: list[ScheduleEntry] = []
        for entry in entries:
            if not entry.date_iso:
                continue
            try:
                entry_date = datetime.fromisoformat(entry.date_iso).date()
            except ValueError:
                continue
            if week_start <= entry_date <= week_end:
                filtered.append(entry)
        return filtered if filtered else entries

    # Cette branche ne filtre pas si aucune indication temporelle n'est présente.
    return entries


def schedule_lookup(promotion: str, query_text: str = "") -> list[ScheduleEntry]:
    # Cette fonction récupère les horaires d'une promotion puis applique un filtre éventuel.
    html = _fetch_schedule_html(promotion)
    entries = _extract_entries_from_html(html)

    if query_text:
        filtered_entries = _filter_entries(entries, query_text)
        if filtered_entries:
            return filtered_entries

    return entries