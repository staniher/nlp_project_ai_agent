# Ce module centralise toute la configuration du projet.

from __future__ import annotations  # Cette ligne active les annotations modernes.

import os  # Cette ligne importe l'accès aux variables d'environnement.


# =========================
# Configuration OpenAI
# =========================

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")  # Cette ligne lit la clé API OpenAI.
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-nano")  # Cette ligne lit le modèle OpenAI par défaut.

# Cette ligne active ou désactive l'utilisation générale d'OpenAI.
USE_OPENAI_TOOL_CALLING = os.getenv("USE_OPENAI_TOOL_CALLING", "false").lower() == "true"

# Cette ligne active ou désactive le secours LLM dans la version hybride.
USE_HYBRID_LLM_FALLBACK = os.getenv("USE_HYBRID_LLM_FALLBACK", "false").lower() == "true"


# =========================
# Configuration HTTP / Scraping
# =========================

BASE_UAC_URL = "https://www.uaconline.edu.cd"  # Cette ligne définit l'URL de base du site UAC.
SCHEDULE_URL = f"{BASE_UAC_URL}/horairecours"  # Cette ligne définit l'URL des horaires.
CALENDAR_URL = f"{BASE_UAC_URL}/calendrieracademique"  # Cette ligne définit l'URL du calendrier académique.
NEWS_BASE_URL = BASE_UAC_URL  # Cette ligne définit l'URL de base pour les news UAC.

REQUEST_TIMEOUT = 20  # Cette ligne fixe le délai maximum des requêtes HTTP en secondes.
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"  # Cette ligne définit le User-Agent.


# =========================
# Configuration mémoire / app
# =========================

MAX_HISTORY_MESSAGES = 10  # Cette ligne fixe une petite mémoire courte.
APP_NAME = "UAC Student Agent Hybrid"  # Cette ligne définit le nom logique de l'application.
APP_MODE = "hybrid_rules_first"  # Cette ligne définit le mode principal de l'application.