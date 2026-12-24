"""Les annonces et le calendrier, lus en direct sur le site. Seuls les titres sont repris."""
import re
import threading
import time
import urllib.request
from html import unescape

from .texte import sans_accents

SITE = "https://uaconline.edu.cd/"
_memoire, _verrou = {}, threading.Lock()


def lire(page):
    with _verrou:
        garde = _memoire.get(page)
    if garde and time.time() - garde[0] < 600:
        return garde[1]
    with urllib.request.urlopen(urllib.request.Request(SITE + page, headers={"User-Agent": "assistant-uac"}),
                                timeout=15) as r:
        html = r.read().decode("utf-8", "replace")
    with _verrou:
        _memoire[page] = (time.time(), html)
    return html


def analyser_annonces(html):
    """[(titre, adresse)], de la plus récente à la plus ancienne."""
    trouvees = {}
    for numero, texte in re.findall(r'<a[^>]+href="[^"]*lecture\?uacnews=(\d+)[^"]*"[^>]*>(.*?)</a>', html, re.S):
        titre = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", texte))).strip()
        if len(titre) > 15:
            trouvees.setdefault(int(numero), titre)
    return [(trouvees[n], f"{SITE}lecture?uacnews={n}") for n in sorted(trouvees, reverse=True)]


def repondre(question):
    """(texte, sources) pour une demande de liste, sinon None : la question suit alors le chemin normal."""
    q = sans_accents(question)
    if re.search(r"\b(internet|web|google|monde|pays|rdc|congo|kinshasa|goma|beni|bukavu|lubumbashi|politique|sport\w*|football)\b",
                 re.sub(r"assomption au congo", "", q)) and not re.search(r"\buac\b|assomption", q):
        return None                      # l'actualité hors de l'UAC n'est pas une annonce de l'UAC
    if re.search(r"\b(annonces?|actualites?|nouvelles recentes|dernieres nouvelles)\b", q):
        try:
            annonces = analyser_annonces(lire("accueil"))[:5]
        except OSError:
            annonces = []
        if not annonces:
            return "Je n'arrive pas à lire les annonces en ce moment. Consultez la page d'accueil.", [SITE]
        return ("Dernières annonces publiées :\n" + "\n".join(f"- {t}" for t, _ in annonces),
                [a for _, a in annonces])
    if "calendrier" in q and len(q.split()) <= 7:
        annee = None
        try:
            annee = re.search(r"CALENDRIER ACAD[^<]{0,40}?(20\d\d\s*-\s*20\d\d)", unescape(lire("calendrieracademique")))
        except OSError:
            pass
        suite = f" Il porte sur l'année {annee[1]}." if annee else ""
        return ("Le calendrier académique complet est sur la page officielle." + suite +
                " Vous pouvez aussi me demander une date précise, par exemple les examens ou les vacances.",
                [SITE + "calendrieracademique"])
    return None
