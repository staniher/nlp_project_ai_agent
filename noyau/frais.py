"""Les frais académiques, lus dans une table et jamais rédigés par l'IA.

Chaque année : changer ANNEE, RELEVE et BAREME, puis relancer les tests.
Seul le montant par promotion est ici : aucun nom, aucun effectif, aucune situation d'étudiant.
"""
import re

from . import systeme
from .texte import sans_accents

ANNEE = "2026-2027"
RELEVE = "comptabilité de l'UAC, relevé du 24 décembre 2026"
CONTACT = "administrateur.budget@uaconline.edu.cd"
BAREME = {                       # niveau -> montant en dollars -> filières (codes de la comptabilité sans « LMD_L1 »)
    "L1": {480: "CA DVR GAP SPS", 500: "GEOT IAGE IGAF MG", 505: "ARC GC GE GI", 575: "PH"},
    "L2": {495: "CA DVR GAP SPS", 525: "ARC GC GE GI", 530: "GEOT IAGE IGAF MG", 585: "PH-SSC"},
    "L3": {685: "CA DVR GAP SPS", 715: "ARC GC GE GI", 720: "GEOT IAGE IGAF MG", 805: "PH-SSC"},
    "M1": {575: "CSO EDD GAP GEDR PCL PS", 600: "GRHRP IMSI ME SRI", 615: "ILSI MARP SOA"},
    "M2": {815: "CSO GAP PCL", 840: "GRHRP IMSI ME SRI", 860: "ILSI SOA"},
}
PREPA = 485
# Promotions présentes à la comptabilité, mais dont le montant affiché est 0 $ : on le dit, on ne devine pas.
SANS_MONTANT = set("""L1GEM L1GENV L1GM L2GEM L2GENV L2GM L2PH L2PH-BE L3GEM L3GM L3PH L3PH-BE
M1GEM M1MGIL M1PR M1PSC M1SPS-PCL M1TR M2EDD M2MARP M2PSC M2SPS-PCL""".split())
MONTANTS = {niveau + f: m for niveau, lignes in BAREME.items() for m, noms in lignes.items() for f in noms.split()}
FILIERES = {code[2:] for code in MONTANTS} | {code[2:] for code in SANS_MONTANT}


def codes(question):
    """Les promotions nommées. Comprend M1SOA, « M1 SOA », LMD_M1SOA, et LMD_MSOA (les deux années)."""
    brut = re.sub(r"\bLMD[_\s-]*", "", question, flags=re.I)
    texte = re.sub(r"\b([LM])\s*([123])\s+(?=[A-Z]{2})", r"\1\2", sans_accents(brut).upper())
    connus = set(MONTANTS) | SANS_MONTANT
    trouves = [mot for mot in re.findall(r"[A-Z0-9-]+", texte) if mot in connus]
    if trouves or re.search(r"\b[LM]\s*[123]\b", texte):
        return list(dict.fromkeys(trouves))
    for mot in re.findall(r"[A-Z-]+", brut):          # sans année d'études : seulement si c'est écrit en majuscules
        for debut, filiere in (("LM", mot), (mot[0], mot[1:])):
            if filiere in FILIERES and debut[0] in "LM":
                return sorted(c for c in connus if c[0] in debut and c[2:] == filiere)
    return []


def phrase(code):
    if code in MONTANTS:
        return f"{code} : {MONTANTS[code]} $"
    return f"{code} : montant pas encore indiqué par la comptabilité"


def repondre(question):
    """(texte, sources), ou None si la question ne porte pas sur les frais académiques de cette année."""
    q = sans_accents(question)
    if not re.search(r"\b(frais|cout\w*|pay\w*|combien|montant|prix|tarif|minerval)\b", q):
        return None
    if re.search(r"rattrap|inscri|solde|reste|dette|session|bibliothe|concours|horaire|echeanc|tranche|mois|diplome|"
                 r"repas|credit|etudiants|202[0-5]\D{1,3}202[0-6]", q):
        return None
    fin = f"\nSource : {RELEVE}. Pour une situation personnelle, écrivez à {CONTACT}."
    trouves = codes(question)
    annee, direct = systeme.bareme() if trouves else (None, None)
    if direct:                           # liaison en place : montants lus à la comptabilité, toujours à jour
        lignes = [f"- {c} : {systeme.montant(direct[c])}" if direct.get(c) else
                  f"- {c} : montant pas encore indiqué par la comptabilité" for c in trouves]
        return f"Frais {annee} par étudiant :\n" + "\n".join(lignes) + (
            f"\nSource : comptabilité de l'UAC. Pour une situation personnelle, écrivez à {CONTACT}."), []
    if len(trouves) == 1 and trouves[0] in MONTANTS:
        code = trouves[0]
        return f"Pour {ANNEE}, les frais de {code} sont de {MONTANTS[code]} $ par étudiant.{fin}", []
    if trouves:
        return f"Frais {ANNEE} par étudiant :\n" + "\n".join("- " + phrase(c) for c in trouves) + fin, []
    if re.search(r"\bprepa|\bpre-?\s?licence", q):
        return f"Pour {ANNEE}, les frais de l'année préparatoire sont de {PREPA} $ par étudiant.{fin}", []
    trouve = re.search(r"\b([lm])\s*([123])\b", q) or re.search(r"\b([lm])(?:icence|aster)\s*([123])\b", q)
    if trouve and (niveau := (trouve[1] + trouve[2]).upper()) in BAREME:
        lignes = "\n".join(f"- {noms.replace(' ', ', ')} : {m} $" for m, noms in BAREME[niveau].items())
        return f"Frais {ANNEE} en {niveau}, par étudiant et selon la filière :\n{lignes}{fin}", []
    if re.search(r"frais (academiques?|d.etudes?)|combien (coute|dois|doit|faut|payer|paie|va)|minerval", q):
        tous = [*MONTANTS.values(), PREPA]
        return (f"Pour {ANNEE}, les frais vont de {min(tous)} $ à {max(tous)} $ par étudiant, selon la promotion. "
                f"Indiquez la vôtre, par exemple « frais L1 IAGE » ou « frais M1 SOA ».{fin}"), []
    return None
