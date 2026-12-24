"""Couche 4 : les droits. L'identité vient de la session, jamais du texte de la conversation."""
from .donnees import SEUIL_COTES, UTILISATEURS

NIVEAUX = {
    "visiteur": {"public"},
    "etudiant": {"public"},
    "enseignant": {"public", "enseignant"},
    "scolarite": {"public", "enseignant"},
}


def niveaux_documents(utilisateur):
    return NIVEAUX[UTILISATEURS[utilisateur]["role"]]


def verifier(base, utilisateur, nom, args):
    """Renvoie (autorisé, motif)."""
    role = UTILISATEURS[utilisateur]["role"]
    if nom in ("consulter_notes", "consulter_solde", "demander_attestation"):
        if role == "scolarite":
            return True, ""
        if role == "enseignant" and nom == "consulter_notes":
            return True, ""        # limité ensuite à ses propres cours
        if role == "etudiant" and args.get("matricule") == utilisateur:
            if nom == "consulter_notes":     # comme sur le portail : cotes après vérification des frais
                paye = base.execute("SELECT paye FROM soldes WHERE matricule = ?", (utilisateur,)).fetchone()
                if not paye or paye[0] < SEUIL_COTES:
                    return False, "Vos cotes seront visibles une fois vos frais en ordre. Voyez la comptabilité."
            return True, ""
        return False, "Vous n'avez pas le droit de consulter ce dossier."
    return nom == "envoyer_courriel", "Outil non autorisé."


def filtre_enseignant(utilisateur):
    return utilisateur if UTILISATEURS[utilisateur]["role"] == "enseignant" else None
