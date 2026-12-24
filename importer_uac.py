"""Récupérer des pages publiques de l'UAC pour préparer le corpus.

python importer_uac.py                      les pages de la liste ci-dessous
python importer_uac.py https://uaconline.edu.cd/lecture?uacnews=431

Le texte arrive dans a_valider/, jamais directement dans corpus/ : une personne le relit,
le découpe en sections « ## », complète l'en-tête, puis le déplace. À lancer avec l'accord de l'UAC.
"""
import datetime
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

SITE = "uaconline.edu.cd"
PAGES = [f"https://{SITE}/{p}" for p in
         ("calendrieracademique", "contact", "organisation",
          *(f"lecture?uacnews={n}" for n in (174, 205, 225, 313, 338, 415, 420, 431)))]
BLOCS = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th"}
IGNORES = {"script", "style", "nav", "header", "footer", "form", "noscript"}


class Texte(HTMLParser):
    def __init__(self):
        super().__init__()
        self.morceaux, self.niveau = [], 0

    def handle_starttag(self, balise, attributs):
        self.niveau += balise in IGNORES
        if balise in BLOCS:
            self.morceaux.append("\n")

    def handle_endtag(self, balise):
        if balise in IGNORES and self.niveau:
            self.niveau -= 1

    def handle_data(self, donnees):
        if not self.niveau:
            self.morceaux.append(donnees)

    def resultat(self):
        lignes = (re.sub(r"\s+", " ", l).strip() for l in "".join(self.morceaux).split("\n"))
        return "\n".join(l for l in lignes if l)


# Le bas des pages contient les commentaires des visiteurs, avec leur nom. Ils sont exclus pour deux
# raisons : ce sont des données personnelles, et n'importe qui peut y écrire un ordre destiné à l'IA.
DEBUT = "LIRE L'ARTICLE EN DETAIL"
FINS = {"Commentaires", "Commenter", "Nouvelles Recentes", "SUBSCRIBE", "TO OUR NEWSLETTER"}


def extraire(html):
    lecteur = Texte()
    lecteur.feed(html)
    lignes = lecteur.resultat().replace("\u2019", "'").split("\n")
    debut = next((i + 1 for i, l in enumerate(lignes) if l.upper() == DEBUT), 0)
    fin = next((i for i, l in enumerate(lignes) if i >= debut and l in FINS), len(lignes))
    return "\n".join(lignes[debut:fin])


def importer(adresse, dossier):
    hote = urllib.parse.urlsplit(adresse).hostname or ""
    if hote != SITE and not hote.endswith("." + SITE):
        raise ValueError(f"adresse hors de {SITE} : {adresse}")
    requete = urllib.request.Request(adresse, headers={"User-Agent": "campus-ia (cours UAC)"})
    with urllib.request.urlopen(requete, timeout=30) as r:
        texte = extraire(r.read().decode(r.headers.get_content_charset() or "utf-8", "replace"))
    nom = re.sub(r"[^a-z0-9]+", "-", adresse.split("//")[1].lower()).strip("-")
    (dossier / f"{nom}.md").write_text(
        f"---\ntitre: À COMPLÉTER\nacces: À COMPLÉTER\nannee: À COMPLÉTER\nsource: {adresse}\n"
        f"statut: importé le {datetime.date.today()}, non validé\n---\n## À DÉCOUPER\n{texte}\n", encoding="utf-8")
    return nom


if __name__ == "__main__":
    sortie = pathlib.Path("a_valider")
    sortie.mkdir(exist_ok=True)
    for page in sys.argv[1:] or PAGES:
        try:
            print("importé :", importer(page, sortie))
        except (OSError, ValueError) as e:
            print("échec   :", page, "-", e)
        time.sleep(2)      # ménager le serveur
