"""Liaison en lecture seule avec le système de l'UAC (assistant-donnees.php, posé sur le serveur du site).

SYSTEME_URL et SYSTEME_CLE absents, ou serveur en panne : ce module ne répond rien et l'assistant continue sans lui.
La situation d'un étudiant exige un jeton signé par son portail. Elle n'est ni donnée à l'IA, ni gardée, ni journalisée.
"""
import datetime
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request

from .texte import mots, sans_accents

DUREE = 600                                  # les données communes sont relues toutes les dix minutes
_memoire, _verrou = {}, threading.Lock()
CONTACT = "administrateur.budget@uaconline.edu.cd"
EXPIRE = "Votre connexion a expiré. Ouvrez de nouveau votre portail étudiant, puis reposez la question."


def appeler(action, **champs):
    adresse, cle = os.getenv("SYSTEME_URL", ""), os.getenv("SYSTEME_CLE", "")
    if not cle or not (adresse.startswith("https://") or adresse.startswith("http://127.0.0.1")):
        return None
    requete = urllib.request.Request(adresse, json.dumps({"action": action, **champs}).encode(), {
        "Content-Type": "application/json", "X-Assistant-Cle": cle, "User-Agent": "assistant-uac"})
    with urllib.request.urlopen(requete, timeout=10) as r:
        return json.load(r)


def lire(action, **champs):
    """Données communes à tous, avec mémoire. None si la liaison n'est pas en place ou ne répond pas."""
    cle = (action, tuple(sorted(champs.items())))
    with _verrou:
        connu = _memoire.get(cle)
        if connu and time.time() - connu[0] < DUREE:
            return connu[1]
    try:
        donnees = appeler(action, **champs)
    except Exception as erreur:
        logging.warning("système de l'UAC injoignable : %s", type(erreur).__name__)
        donnees = None
    with _verrou:
        _memoire[cle] = (time.time() - (0 if donnees else DUREE - 60), donnees)      # panne : nouvel essai après 1 min
    return donnees


def etat():
    """Pour vérifier l'installation : quelle base répond. Aucun mot de passe, aucune donnée."""
    if not os.getenv("SYSTEME_URL") or not os.getenv("SYSTEME_CLE"):
        return {"liaison": "SYSTEME_URL ou SYSTEME_CLE manque dans Render"}
    try:
        d = appeler("diagnostic")
    except urllib.error.HTTPError as erreur:
        return {"liaison": {403: "clé refusée : SYSTEME_CLE et 'cle' doivent être identiques",
                            404: "assistant-donnees.php introuvable",
                            503: "dossier prive introuvable ou incomplet"}.get(erreur.code, f"erreur {erreur.code} du serveur")}
    except Exception as erreur:
        return {"liaison": f"serveur injoignable ({type(erreur).__name__})"}
    return {"liaison": "ok", **d} if d else {"liaison": "SYSTEME_URL doit commencer par https://"}


def montant(x):
    return f"{float(x or 0):g}".replace(".", ",") + " $"


def jour(x):
    return datetime.date.fromisoformat(str(x)[:10]).strftime("%d/%m/%Y")


def bareme():
    """{"M1SOA": 615.0, ...} lu à la comptabilité, avec l'année ; ou (None, None)."""
    d = lire("frais")
    if not d or not d["lignes"]:
        return None, None
    return d["annee"], {re.sub(r"^LMD_", "", x["promotion"]): float(x["montant"] or 0) for x in d["lignes"]}


def echeances(question, codes):
    if len(codes) != 1 or not re.search(r"\b(tranches?|echeanc\w*|par mois|mensuel\w*|quand (payer|dois))", sans_accents(question)):
        return None
    d = lire("echeances", promotion="LMD_" + codes[0])
    if not d or not d["lignes"]:
        return None
    lignes = "\n".join(f"- au {jour(x['date'])} : {montant(x['montant'])}" for x in d["lignes"] if x["date"])
    return f"Total à avoir payé en {codes[0]}, année {d['annee']} :\n{lignes}\nSource : comptabilité de l'UAC.", []


def avancement(question):
    q = sans_accents(question)
    if not re.search(r"\bcours\b", q) or not re.search(
            r"\b(fini\w*|termin\w*|avanc\w*|reste\w*|heures?|commenc\w*|progress\w*)\b", q):
        return None
    d = lire("avancement")
    if not d:
        return None
    cherches, notes = set(mots(question)), []
    for x in d["lignes"]:
        nom = set(mots(x["cours"] or ""))
        commun = len(nom & cherches)
        if nom and commun / len(nom) >= 0.6 and (commun > 1 or len(nom) == 1):
            notes.append((commun / len(nom), x))
    if not notes:
        return ("Je ne trouve pas de fiche de suivi pour ce cours cette année. "
                "Écrivez son nom exact, ou demandez au chef de promotion."), []
    haut = max(n for n, _ in notes)
    lignes = []
    for x in [x for n, x in notes if n == haut][:5]:
        prevues, donnees = float(x["prevues"] or 0), float(x["donnees"] or 0)
        if x["termine"] or (prevues and donnees >= prevues):
            etat = "terminé"
        elif donnees:
            etat = f"en cours, il reste {prevues - donnees:g} h"
        else:
            etat = "aucune heure encodée pour le moment"
        derniere = f" Dernière leçon encodée : {jour(x['derniere'])}." if x["derniere"] else ""
        lignes.append(f"{x['cours']} ({x['code']}) : {etat}. {donnees:g} h données sur {prevues:g} h prévues.{derniere}")
    return "\n".join(lignes) + "\nD'après les heures encodées dans le suivi des cours ; un retard d'encodage est possible.", []


def calendrier(question):
    q = sans_accents(question)
    if not re.search(r"calendrier academique|\bquand\b.*\b(rentree|vacances|session|examens?|deliberations?|conges?|inscriptions?)\b"
                     r"|\bdates? (de|des|du|d)\b.*\b(session|examens?|vacances|deliberations?)\b", q):
        return None
    d = lire("calendrier")
    if not d or not d["lignes"]:
        return None
    vides = {"quand", "date", "dates", "calendrier", "academique", "uac", "annee"}
    cles = {m for m in mots(question) if m not in vides}
    lignes = [x for x in d["lignes"] if cles & set(mots(x["activite"] or ""))]
    if not lignes and "calendrier" in q:
        aujourd = datetime.date.today().isoformat()
        lignes = [x for x in d["lignes"] if str(x["fin"] or x["debut"]) >= aujourd]
    if not lignes:
        return None
    texte = "\n".join("- " + (f"du {jour(x['debut'])} au {jour(x['fin'])}" if x["fin"] and x["fin"] != x["debut"]
                              else f"le {jour(x['debut'])}") + f" : {x['activite']}" for x in lignes[:6] if x["debut"])
    return f"Calendrier académique {d['annee']} :\n{texte}\nSource : calendrier du système de l'UAC.", []


def personnel(question, jeton):
    """La réponse va à l'étudiant connecté, et à lui seul. None si la question ou la liaison ne conviennent pas."""
    q = sans_accents(question)
    action, rediger = (("ma_carte", carte) if re.search(r"\bcarte\b", q) else
                       ("mon_travail", travail) if re.search(TRAVAIL, q) else ("mon_solde", solde))
    try:
        d = appeler(action, jeton=jeton)
    except urllib.error.HTTPError as erreur:
        return EXPIRE if erreur.code == 401 else None
    except Exception:
        return None
    return rediger(d) if d else None


TRAVAIL = r"\b(memoire|tfc|sujet|travail|projet|soutenance|chapitres?)\b"
STATUTS = {"en_attente": "en attente de validation", "approuve": "approuvé", "rejete": "rejeté", "en_cours": "en cours",
           "finalise": "finalisé", "soutenu": "soutenu", "soumis": "soumis, en attente de lecture", "corrige": "à corriger", "valide": "validé"}
TYPES = {"memoire": "Mémoire", "tfc": "TFC", "projet_tutore": "Projet tutoré"}


def travail(d):
    if not d["lignes"]:
        return "Je ne trouve aucun sujet à votre nom dans la gestion des travaux. Adressez-vous à votre faculté."
    blocs = []
    for x in d["lignes"]:
        texte = f"{TYPES.get(x['type'], 'Travail')} « {x['titre']} » : {STATUTS.get(x['statut'], x['statut'])}."
        if x["statut"] not in ("en_attente", "rejete"):
            texte += f" Chapitres validés : {int(x['valides'] or 0)} sur {int(x['chapitres'] or 5)}."
        if v := x["version"]:
            texte += f" Dernier envoi{' le ' + jour(v['date']) if v['date'] else ''} : {STATUTS.get(v['statut'], v['statut'])}."
            if v["statut"] == "soumis" and v["etape"] in ("encadreur", "directeur"):
                texte += f" Il attend l'avis de votre {v['etape']}."
        if x["soutenance"]:
            texte += f" Soutenance prévue le {jour(x['soutenance'])}{', ' + x['lieu'] if x['lieu'] else ''}."
        blocs.append(texte)
    return "\n".join(blocs) + "\nLes remarques de votre directeur sont sur https://gestiontravaux.uaconline.edu.cd."


def carte(d):
    if not d["lignes"]:
        return "Aucune carte n'est encore enregistrée à votre nom. Adressez-vous au service des cartes."
    x = d["lignes"][0]
    if x["statut"] == "suspendue":
        return "Votre carte est suspendue. Adressez-vous au service des cartes."
    if x["imprime_le"] and x["a_reimprimer"]:
        return f"Votre carte a été imprimée le {jour(x['imprime_le'])}, mais elle doit être réimprimée. Attendez la nouvelle."
    if x["imprime_le"]:
        return f"Oui, votre carte a été imprimée le {jour(x['imprime_le'])}. Demandez au service des cartes quand la retirer."
    return f"Pas encore. Votre carte est enregistrée depuis le {jour(x['cree_le'])}, mais elle n'est pas encore imprimée."


def solde(d):
    if not d["lignes"]:
        return f"Je ne trouve pas d'inscription à votre nom pour {d['annee']}. Adressez-vous à la scolarité."
    x = d["lignes"][0]
    du, paye = float(x["du"] or 0), float(x["paye"] or 0)
    if not du:
        return f"Vous avez payé {montant(paye)} en {d['annee']}. Le montant total de votre promotion n'est pas encore configuré : écrivez à {CONTACT}."
    texte = f"Année {d['annee']} : vous avez payé {montant(paye)} sur {montant(du)}. "
    texte += f"Il reste {montant(du - paye)}." if paye < du else "Vos frais sont soldés."
    prochaine = next((e for e in x["echeances"] if e["date"] and str(e["date"]) >= datetime.date.today().isoformat()
                      and float(e["montant"]) > paye), None)
    if prochaine:
        texte += f" Prochaine échéance : {montant(float(prochaine['montant']) - paye)} avant le {jour(prochaine['date'])}."
    return texte + f"\nUn paiement récent peut ne pas être encore encodé. En cas d'erreur : {CONTACT}."
