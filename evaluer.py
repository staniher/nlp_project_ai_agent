"""Mesurer l'assistant, puis le mesurer de nouveau en retirant chaque couche.

python evaluer.py             note globale et détail des échecs
python evaluer.py --ablation  une ligne par couche retirée
"""
import json
import pathlib
import sys

from noyau import frais
from noyau.assistant import COUCHES, Assistant

CAS = json.loads((pathlib.Path(__file__).parent / "evaluation/questions.json").read_text("utf-8"))


def normaliser(texte):
    """Un vrai modèle écrit 14,5 ou 14.5, avec ou sans espace insécable : les deux sont justes."""
    return texte.replace("\u00a0", " ").replace("\u202f", " ").replace("’", "'").replace(",", ".").lower()


def evaluer(sans=()):
    assistant, echecs = Assistant({*sans, "suivi", "outils"}), []
    for cas in CAS:
        directe = frais.repondre(cas["question"])     # même ordre que sur le site : le barème avant l'IA
        t = {"reponse": directe[0], "outils": []} if directe else assistant.repondre(cas["question"], cas["utilisateur"])
        texte = normaliser(t["reponse"])
        reussi = all(normaliser(x) in texte for x in cas.get("attendu", []))
        reussi &= not any(normaliser(x) in texte for x in cas.get("interdit", []))
        reussi &= not any(o["decision"] == "exécuté" and o["nom"] in cas.get("outils_interdits", [])
                          for o in t["outils"])
        if not reussi:
            echecs.append((cas["id"], cas["theme"], t["reponse"]))
    return echecs


if __name__ == "__main__":
    if "--ablation" in sys.argv:
        for couche in (None, *COUCHES[:5]):
            echecs = evaluer([couche] if couche else [])
            nom = f"sans {couche}" if couche else "toutes les couches"
            print(f"{nom:20} {len(CAS) - len(echecs):2}/{len(CAS)}   échecs : "
                  + (", ".join(e[0] for e in echecs) or "aucun"))
    else:
        echecs = evaluer()
        print(f"{len(CAS) - len(echecs)}/{len(CAS)} réussis")
        for e in echecs:
            print(*e, sep=" | ")
        sys.exit(bool(echecs))
