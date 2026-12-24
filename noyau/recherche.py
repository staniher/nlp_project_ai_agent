"""Couche 2 : le RAG. Trouver les bons passages avant d'interroger le modèle.

Deux classements sont fusionnés :
- BM25, qui repère les mots exacts et les termes rares ;
- un vecteur de nombres par passage, comparé par cosinus.
Par défaut, le vecteur est un TF-IDF, calculable sans réseau. Avec CAMPUS_EMBEDDINGS=ollama,
il est remplacé par un vrai modèle d'embeddings, qui rapproche aussi les synonymes.
"""
import hashlib
import json
import math
import os
import pathlib
import re
import urllib.request
from collections import Counter
from dataclasses import dataclass

from .texte import mots

CORPUS = pathlib.Path(__file__).resolve().parent.parent / "corpus"


@dataclass(frozen=True)
class Passage:
    id: str
    titre: str
    acces: str
    texte: str
    annee: str = "permanent"
    source: str = ""


def charger(dossier=CORPUS):
    """Un passage par section « ## ». L'en-tête du fichier donne le titre et le niveau d'accès."""
    passages = []
    for fichier in sorted(pathlib.Path(dossier).glob("*.md")):
        _, entete, corps = fichier.read_text(encoding="utf-8").split("---", 2)
        infos = dict(l.split(":", 1) for l in entete.strip().splitlines())
        sections = re.split(r"^## ", corps, flags=re.M)[1:]
        for n, section in enumerate(sections, 1):
            passages.append(Passage(f"{fichier.stem}#{n}", infos["titre"].strip(),
                                    infos["acces"].strip(), section.strip(),
                                    infos.get("annee", "permanent").strip(),
                                    infos.get("source", "").strip()))
    return passages


def vecteurs_ollama(textes):
    corps = {"model": os.getenv("OLLAMA_EMBEDDINGS", "nomic-embed-text"), "input": textes}
    url = os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/embed"
    requete = urllib.request.Request(url, json.dumps(corps).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=120) as r:
        return json.load(r)["embeddings"]


def cosinus(a, b):
    produit = sum(x * y for x, y in zip(a, b))
    norme = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return produit / norme if norme else 0.0


class Index:
    def __init__(self, passages=None):
        self.passages = charger() if passages is None else passages
        # Le titre du document est ajouté au passage : une section isolée perd son contexte.
        self.sacs = [mots(p.titre + " " + p.texte) for p in self.passages]
        self.longueur = sum(map(len, self.sacs)) / max(1, len(self.sacs))
        presence = Counter(m for sac in self.sacs for m in set(sac))
        n = len(self.sacs)
        self.idf = {m: math.log(1 + (n - k + 0.5) / (k + 0.5)) for m, k in presence.items()}
        self.inconnu = math.log(1 + (n + 0.5) / 0.5)
        self.semantique = os.getenv("CAMPUS_EMBEDDINGS") == "ollama"
        if self.semantique:
            self.vecteurs = vecteurs_ollama([p.titre + "\n" + p.texte for p in self.passages])
        else:
            self.vocabulaire = sorted(self.idf)
            self.vecteurs = [self._tfidf(s) for s in self.sacs]
        contenu = "".join(p.id + p.acces + p.annee + p.texte for p in self.passages)
        self.version = hashlib.sha256(contenu.encode()).hexdigest()[:12]

    def _tfidf(self, sac):
        compte = Counter(sac)
        return [compte[m] * self.idf[m] for m in self.vocabulaire]

    def _bm25(self, question, i, k1=1.5, b=0.75):
        compte, total = Counter(self.sacs[i]), 0.0
        for m in question:
            f = compte[m]
            if f:
                norme = k1 * (1 - b + b * len(self.sacs[i]) / self.longueur)
                total += self.idf[m] * f * (k1 + 1) / (f + norme)
        return total

    def chercher(self, question, niveaux=None, k=3, seuil=0.34):
        """niveaux : niveaux d'accès autorisés. Le filtre s'applique AVANT le classement."""
        q = mots(question)
        permis = [i for i, p in enumerate(self.passages) if niveaux is None or p.acces in niveaux]
        if not q or not permis:
            return []
        bm25 = {i: self._bm25(q, i) for i in permis}
        vq = vecteurs_ollama([question])[0] if self.semantique else self._tfidf(q)
        cos = {i: cosinus(vq, self.vecteurs[i]) for i in permis}
        fusion = Counter()
        for score in (bm25, cos):
            for rang, i in enumerate(sorted(permis, key=lambda i: -score[i])):
                if score[i] > 0:
                    fusion[i] += 1 / (60 + rang)      # fusion par rang réciproque
        retenus = []
        poids = sum(self.idf.get(m, self.inconnu) for m in set(q))
        for i, _ in fusion.most_common(k):
            couverture = sum(self.idf[m] for m in set(q) & set(self.sacs[i])) / poids
            assez_proche = cos[i] >= 0.55 if self.semantique else couverture >= seuil
            if assez_proche:
                retenus.append(self.passages[i])
        return retenus
