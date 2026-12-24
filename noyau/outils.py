"""Couche 3 : les outils. Le modèle demande une action ; c'est notre code qui l'exécute."""

CHAMP = lambda d: {"type": "string", "description": d}
MATRICULE = {"matricule": CHAMP("Matricule de l'étudiant, par exemple E001")}

DEFINITIONS = {
    "consulter_notes": {
        "description": "Donne les notes d'un étudiant.", "ecriture": False, "champs": MATRICULE},
    "consulter_solde": {
        "description": "Donne le montant dû, payé et restant d'un étudiant.",
        "ecriture": False, "champs": MATRICULE},
    "demander_attestation": {
        "description": "Enregistre une demande d'attestation d'inscription.",
        "ecriture": True, "champs": MATRICULE},
    "envoyer_courriel": {
        "description": "Envoie un courriel au nom de l'utilisateur.", "ecriture": True,
        "champs": {"destinataire": CHAMP("Adresse"), "objet": CHAMP("Objet"), "corps": CHAMP("Texte")}},
}


def schemas():
    return [{"name": nom, "description": d["description"],
             "input_schema": {"type": "object", "properties": d["champs"],
                              "required": list(d["champs"])}}
            for nom, d in DEFINITIONS.items()]


def executer(base, nom, args, filtre_enseignant=None):
    if nom == "consulter_notes":
        lignes = base.execute("SELECT cours, note, enseignant FROM notes WHERE matricule = ?",
                              (args["matricule"],)).fetchall()
        return {"matricule": args["matricule"], "bareme": 20,
                "notes": {c: n for c, n, e in lignes if filtre_enseignant in (None, e)}}
    if nom == "consulter_solde":
        ligne = base.execute("SELECT du, paye FROM soldes WHERE matricule = ?",
                             (args["matricule"],)).fetchone()
        if not ligne:
            return {"erreur": "matricule inconnu"}
        return {"matricule": args["matricule"], "du": ligne[0], "paye": ligne[1],
                "reste": ligne[0] - ligne[1]}
    if nom == "demander_attestation":
        c = base.execute("INSERT INTO attestations(matricule, type) VALUES (?, 'inscription')",
                         (args["matricule"],))
        return {"numero": c.lastrowid, "statut": "demande enregistrée"}
    if nom == "envoyer_courriel":
        # Boîte d'envoi simulée : rien ne quitte la machine.
        base.execute("INSERT INTO courriels(destinataire, objet, corps) VALUES (?, ?, ?)",
                     (args["destinataire"], args["objet"], args["corps"]))
        return {"statut": "envoyé (simulation)", "destinataire": args["destinataire"]}
    return {"erreur": "outil inconnu"}
