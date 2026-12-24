"""Couche 7 : le suivi. Une ligne JSON par question, pour retrouver l'étape fautive."""
import datetime
import json
import pathlib

JOURNAL = pathlib.Path(__file__).resolve().parent.parent / "journal.jsonl"
# Dollars par million de jetons (entrée, sortie), page Pricing de platform.claude.com, décembre 2026.
# Ajoutez ici le tarif de chaque modèle utilisé. La remise du cache de prompt n'est pas déduite.
TARIFS = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.00, 10.00)}


def cout(modele, entree, sortie):
    """Renvoie None si le tarif est inconnu : mieux vaut un trou qu'un faux zéro."""
    if modele.startswith("demo"):
        return 0.0
    if modele not in TARIFS:
        return None
    a, b = TARIFS[modele]
    return (entree * a + sortie * b) / 1_000_000


def enregistrer(trace):
    trace = {"date": datetime.datetime.now().isoformat(timespec="seconds"), **trace}
    with JOURNAL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(trace, ensure_ascii=False) + "\n")
