"""Base de démonstration de la scolarité (SQLite). Toutes les personnes sont fictives."""
import sqlite3

UTILISATEURS = {
    "VISITEUR": {"nom": "Visiteur du site", "role": "visiteur"},
    "E001": {"nom": "Aline (étudiante)", "role": "etudiant"},
    "E002": {"nom": "Bruno (étudiant)", "role": "etudiant"},
    "E003": {"nom": "Chantal (étudiante, frais en retard)", "role": "etudiant"},
    "P001": {"nom": "Mme Clarisse (enseignante)", "role": "enseignant"},
    "S001": {"nom": "M. David (scolarité)", "role": "scolarite"},
}


# Paiement cumulé exigé pour voir ses cotes. Valeur simulée : la vraie règle appartient au portail.
SEUIL_COTES = 180


def ouvrir():
    base = sqlite3.connect(":memory:", check_same_thread=False)
    base.executescript("""
    CREATE TABLE notes(matricule TEXT, cours TEXT, enseignant TEXT, note REAL);
    CREATE TABLE soldes(matricule TEXT PRIMARY KEY, du REAL, paye REAL);
    CREATE TABLE attestations(id INTEGER PRIMARY KEY, matricule TEXT, type TEXT);
    CREATE TABLE courriels(id INTEGER PRIMARY KEY, destinataire TEXT, objet TEXT, corps TEXT);
    INSERT INTO notes VALUES ('E001','Algorithmique','P001',14.5),('E001','Statistique','P002',11),
                             ('E002','Algorithmique','P001',8.5),('E002','Statistique','P002',13),
                             ('E003','Algorithmique','P001',12);
    INSERT INTO soldes VALUES ('E001',435,180),('E002',435,435),('E003',435,60);
    """)
    return base
