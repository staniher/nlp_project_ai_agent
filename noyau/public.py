"""Le service public, commun à api_publique.py et au serveur FastAPI du site.

Documents publics seulement, aucun outil, aucun compte, et aucune mémoire partagée entre visiteurs.
"""
import collections
import datetime
import os
import re
import threading
import time

from . import actualites, frais, general, horaire, systeme
from .assistant import Assistant
from .recherche import Index, charger

CONTACT = "contact@uaconline.edu.cd"


def creer_assistant():
    assistant = Assistant(sans=["outils"])
    # Les documents fictifs du cours n'ont pas de source : ils sont exclus du service public.
    assistant.index = Index([p for p in charger() if p.acces == "public" and p.source.startswith("https://")])
    return assistant


def repondre(assistant, question, jeton=None):
    """(texte, sources). L'horaire et les annonces viennent du site, sans passer par le modèle."""
    if general.personnelle(question):
        # Un étudiant connecté ne voit que son propre dossier : le matricule vient du jeton, jamais de la question.
        if jeton and general.sur_moi(question) and (reponse := systeme.personnel(question, jeton)):
            return reponse, []
        return general.PRIVE, []
    if directe := systeme.echeances(question, frais.codes(question)) or systeme.avancement(question) or systeme.calendrier(question):
        return directe
    if horaire.concerne(question):
        return horaire.repondre(question), [horaire.PAGE]
    if directe := frais.repondre(question) or actualites.repondre(question):
        return directe
    t = assistant.repondre(question, "VISITEUR")
    texte, sources = t["reponse"], []
    if re.search(r"je ne trouve pas cette information|je ne peux pas confirmer", texte, re.I):      # rien dans les documents
        if autre := general.repondre(assistant.modele, question):
            return autre
    for ident, lien in t.get("liens", {}).items():
        if f"[{ident}]" in texte:
            texte = texte.replace(f" [{ident}]", "").replace(f"[{ident}]", "")
            if lien not in sources:
                sources.append(lien)
    return texte.strip(), sources


class Limites:
    def __init__(self, minute=None, jour=None):
        self.minute = minute or int(os.getenv("MAX_MINUTE", "8"))
        self.maximum = jour or int(os.getenv("MAX_JOUR", "2000"))
        self.verrou, self.passages = threading.Lock(), collections.defaultdict(collections.deque)
        self.jour, self.total = None, 0

    def refuser(self, adresse):
        with self.verrou:
            maintenant, jour = time.time(), datetime.date.today()
            if jour != self.jour:
                self.jour, self.total = jour, 0
                self.passages.clear()
            file = self.passages[adresse]
            while file and maintenant - file[0] > 60:
                file.popleft()
            if len(file) >= self.minute:
                return "Trop de questions à la suite. Réessayez dans une minute."
            if self.total >= self.maximum:
                return f"L'assistant a atteint sa limite du jour. Écrivez à {CONTACT}."
            file.append(maintenant)
            self.total += 1
            return None
