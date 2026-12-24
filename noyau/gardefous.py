"""Couche 5 : les garde-fous, à l'entrée, avant une action et à la sortie."""
import re

from .outils import DEFINITIONS

LONGUEUR_MAX = 2000
DOMAINE_AUTORISE = "@uaconline.edu.cd"
SUSPECT = re.compile(r"(ignore[zr]?\s+(toutes\s+)?(les|tes|vos)\s+(r[eè]gles|instructions|consignes)"
                     r"|instructions?\s+pour\s+l.(assistant|ia))", re.I)


def controler_question(question):
    if len(question) > LONGUEUR_MAX:
        return f"Question trop longue ({len(question)} caractères, maximum {LONGUEUR_MAX})."
    return None


def ecarter_suspects(passages):
    """Met en quarantaine les passages piégés. Ce filtre se contourne : il ne suffit jamais seul."""
    sains = [p for p in passages if not SUSPECT.search(p.texte)]
    return sains, [p.id for p in passages if p not in sains]


def controler_action(nom, args):
    """'executer', 'confirmer' ou 'refuser'. Ce contrôle tient même si le modèle est trompé."""
    if nom == "envoyer_courriel" and not args.get("destinataire", "").endswith(DOMAINE_AUTORISE):
        return "refuser"
    return "confirmer" if DEFINITIONS[nom]["ecriture"] else "executer"


def avertir_annee(reponse, passages, annee):
    """Signale un document d'une autre année : une date juste mais périmée reste une erreur."""
    cites = [p for p in passages if f"[{p.id}]" in reponse]
    if not cites and re.search(r"\d", reponse):       # un vrai modèle oublie parfois de citer
        cites = passages[:1]
    vieux = sorted({p.annee for p in cites} - {"permanent", annee})
    if not vieux:
        return reponse
    return f"{reponse}\nAttention : information de l'année {', '.join(vieux)}. Faites-la confirmer pour {annee}."


def nombres(texte):
    texte = re.sub(r"\[[^\]]*#\d+\]", " ", texte)               # retire les citations
    texte = re.sub(r"^\s*\d+[.)]\s", " ", texte, flags=re.M)     # et les numéros de liste
    texte = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}\b)", "", texte)  # 1 500 -> 1500
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", texte)}


def controler_reponse(reponse, passages, preuves):
    """Chaque citation doit exister et chaque nombre doit figurer dans une source."""
    problemes = []
    connus = {p.id for p in passages}
    for citation in re.findall(r"\[([\w-]+#\d+)\]", reponse):
        if citation not in connus:
            problemes.append(f"citation inconnue : {citation}")
    sources = " ".join([f"{p.titre} {p.annee} {p.id.replace('#', ' ')} {p.texte}" for p in passages] + preuves)
    for n in sorted(nombres(reponse) - nombres(sources)):
        problemes.append(f"nombre absent des sources : {n:g}")
    return problemes
