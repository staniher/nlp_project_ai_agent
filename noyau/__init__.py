"""Assistant de campus : un modèle et sept couches."""
import os
import pathlib


def _charger_config():
    """Lit config.env (créé par vraie_ia.py). Les variables déjà définies gardent la priorité."""
    fichier = pathlib.Path(__file__).resolve().parent.parent / "config.env"
    if fichier.exists():
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            if "=" in ligne and not ligne.lstrip().startswith("#"):
                nom, valeur = ligne.split("=", 1)
                os.environ.setdefault(nom.strip(), valeur.strip())


_charger_config()
