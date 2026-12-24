"""L'horaire des cours, lu en direct sur la page publique du site.

La réponse vient du site et non du modèle : un horaire ne doit jamais être « rédigé » par une IA.
"""
import datetime
import re
import threading
import time
import urllib.parse
import urllib.request
from html import unescape

from .texte import sans_accents

PAGE = "https://uaconline.edu.cd/horairecours"
PROMOTIONS = set("""L1ARC L1CA L1GAP L1DVR L1GC L1GE L1GEM L1GEOT L1GI L1GM L1IAGE L1IGAF L1MG L1PH L1PS L1SPS
L2ARC L2CA L2GAP L2DVR L2GC L2GE L2GEM L2GEOT L2GI L2GM L2IAGE L2IGAF L2MG L2OS L2PH L2PH-SSC L2PR L2SPS
L3ARC L3CA L3GAP L3DVR L3GC L3GE L3GEM L3GEOT L3GI L3GM L3IAGE L3IGAF L3MG L3PH L3PH-SSC L3SPS
M1CSO M1GAP M1EDD M1EIG M1GED M1GEDR M1GRHRP M1ILSI M1IMSI M1MARP M1ME M1PCL M1PS M1SEMI M1SOA M1SRI M1TRU
M2CSO M2GAP M2EDD M2GRHRP M2ILSI M2IMSI M2ME M2PCL M2SOA M2SRI PREPA""".split())
MOIS = {"jan": 1, "fev": 2, "mar": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "aou": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
BUTEMBO = datetime.timezone(datetime.timedelta(hours=2))
_memoire, _verrou = {}, threading.Lock()


def promotion(question):
    texte = sans_accents(question).upper()
    texte = re.sub(r"\b([LM])\s*([123])\s+(?=[A-Z]{2})", r"\1\2", texte)       # « L1 IAGE » -> L1IAGE
    for mot in re.findall(r"[A-Z0-9-]+", texte):
        if mot in PROMOTIONS or mot == "PREPARATOIRE":
            return "PREPA" if mot == "PREPARATOIRE" else mot
    return None


def concerne(question):
    q = sans_accents(question)
    direct = re.search(r"\bhoraires?\b|emploi du temps", q)
    cours = promotion(question) and re.search(r"\b(cours|auditoire|salle|aujourd|demain|semaine)", q)
    seul = promotion(question) and len(question.split()) <= 2        # « L1GAP », en réponse à la question posée
    return bool(direct or cours or seul)


def lire_date(texte):
    """« Jeudi le 24 Déc 2026 » -> date. Le site abrège parfois les mois."""
    trouve = re.search(r"(\d{1,2})(?:er)?\s+([a-z]+)\.?\s+(\d{4})", sans_accents(texte))
    if not trouve:
        return None
    mois = next((n for debut, n in MOIS.items() if trouve[2].startswith(debut)), None)
    try:
        return datetime.date(int(trouve[3]), mois, int(trouve[1])) if mois else None
    except ValueError:
        return None


def filtrer(seances, question, aujourdhui=None):
    """Renvoie (séances, période demandée). Sans période, tout est gardé."""
    q, jour = sans_accents(question), aujourdhui or datetime.datetime.now(BUTEMBO).date()
    un = datetime.timedelta(days=1)
    if "demain" in q:
        nom, debut, fin = "demain", jour + un, jour + un
    elif "aujourd" in q:
        nom, debut, fin = "aujourd'hui", jour, jour
    elif "semaine" in q:
        debut = jour - jour.weekday() * un
        if "prochaine" in q:
            debut += 7 * un
        nom, fin = "la semaine " + ("prochaine" if "prochaine" in q else "en cours"), debut + 6 * un
    else:
        return seances, None
    return [s for s in seances if (d := lire_date(s[0])) and debut <= d <= fin], nom


def analyser(html):
    """Extrait [(jour, cours, auditoire)] de la page du site."""
    debut = html.find('class="duration-title"')
    if debut < 0:
        return []
    zone = html[debut:].split("sidebar-widget")[0]
    seances, jour, cours = [], "", ""
    for gras in re.findall(r"<b[^>]*>(.*?)</b>", zone, re.S):
        texte = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", gras))).strip()
        if texte.startswith("Cours :"):
            cours = texte[7:].strip()
        elif texte.startswith("Auditoire :"):
            seances.append((jour, cours, texte[11:].strip()))
        elif texte:
            jour = texte
    return seances


def lire(code):
    with _verrou:
        garde = _memoire.get(code)
    if garde and time.time() - garde[0] < 600:           # dix minutes : le site n'est pas surchargé
        return garde[1]
    valeur = re.sub(r"^([LM]\d)GAP$", r"\1DC_GAP", code)     # code interne du site pour GAP
    corps = urllib.parse.urlencode({"promotion": valeur}).encode()
    requete = urllib.request.Request(PAGE, corps, {"User-Agent": "assistant-uac"})
    with urllib.request.urlopen(requete, timeout=15) as r:
        seances = analyser(r.read().decode("utf-8", "replace"))
    with _verrou:
        _memoire[code] = (time.time(), seances)
    return seances


def repondre(question):
    code = promotion(question)
    if not code:
        return "Pour quelle promotion ? Écrivez par exemple : horaire L1IAGE."
    try:
        seances = lire(code)
    except OSError:
        return f"La page des horaires ne répond pas. Consultez-la directement pour {code}."
    if not seances:
        return f"Aucun horaire n'est publié pour {code} en ce moment. Renseignez-vous à votre décanat."
    choisies, periode = filtrer(seances, question)
    entete = f"Horaire publié pour {code}" + (f", {periode}" if periode else "") + " :"
    if periode and not choisies:
        entete = f"Rien n'est publié pour {code}, {periode}. Prochaines séances affichées sur le site :"
    lignes, dernier = [entete], None
    for jour, cours, auditoire in choisies or seances:
        if jour != dernier:
            lignes.append(f"\n{jour}")
            dernier = jour
        lignes.append(f"- {cours} ({auditoire})")
    return "\n".join(lignes)
