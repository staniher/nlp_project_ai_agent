"""Couche 6 : le cache et l'aiguilleur. Ne pas payer deux fois, ni trop cher."""
import time

from .texte import mots, sans_accents


class Cache:
    def __init__(self, duree=3600):
        self.duree, self.contenu = duree, {}

    @staticmethod
    def cle(question, niveaux, version, couches):
        # Le niveau d'accès fait partie de la clé : sinon le cache contourne les droits.
        return (tuple(mots(question)), tuple(sorted(niveaux or ["tous"])), version,
                tuple(sorted(couches)))

    def lire(self, cle):
        trouve = self.contenu.get(cle)
        return trouve[1] if trouve and time.time() - trouve[0] < self.duree else None

    def ecrire(self, cle, reponse):
        self.contenu[cle] = (time.time(), reponse)


def choisir_taille(question):
    """Règle simple et lisible. Le TP demande de la mesurer, puis de l'améliorer."""
    q = sans_accents(question)
    complexe = any(m in q for m in ("compare", "explique", "pourquoi", "resume", "redige", "analyse"))
    return "grand" if complexe or len(q.split()) > 30 else "petit"
