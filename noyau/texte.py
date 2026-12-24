"""Outils de texte partagés : découper une phrase en mots comparables."""
import re
import unicodedata

MOTS_VIDES = set("""a ai au aux avec ce ces cette combien comment c d dans de des du elle en est et
eux il ils j je l la le les leur lui m ma mais me mes moi mon n ne nos notre nous on ou par pas pour
qu quand que quel quelle quelles quels qui quoi s sa se ses si son sont sur t ta te tes toi ton tu un
une vos votre vous y ete etre fait faire faut peut peux puis doit dois""".split())


def sans_accents(texte):
    forme = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in forme if unicodedata.category(c) != "Mn")


def mots(texte):
    """« Les frais d'inscription » -> ['frais', 'inscri'] (racine grossière de 6 lettres)."""
    bruts = re.findall(r"[a-z0-9]+", sans_accents(texte))
    return [m.rstrip("s")[:6] if not m.isdigit() else m
            for m in bruts if m not in MOTS_VIDES]
