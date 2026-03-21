# Ce module gère une mémoire courte en RAM pour conserver un petit contexte conversationnel.

from collections import defaultdict  # Cette ligne importe un dictionnaire créant automatiquement des listes.
from typing import DefaultDict  # Cette ligne importe le type DefaultDict.
from typing import Dict  # Cette ligne importe le type Dict.
from typing import List  # Cette ligne importe le type List.

from app.config import MAX_HISTORY_MESSAGES  # Cette ligne importe la limite de messages à conserver.


class SessionMemoryStore:  # Cette classe stocke l'historique récent par session.
    def __init__(self) -> None:  # Cette méthode initialise le magasin mémoire.
        self._store: DefaultDict[str, List[Dict[str, str]]] = defaultdict(list)  # Cette ligne crée la structure principale.

    def add_user_message(self, session_id: str, content: str) -> None:  # Cette méthode ajoute un message utilisateur.
        self._store[session_id].append({"role": "user", "content": content})  # Cette ligne ajoute le message à l'historique.
        self._trim(session_id)  # Cette ligne coupe l'historique si nécessaire.

    def add_assistant_message(self, session_id: str, content: str) -> None:  # Cette méthode ajoute un message assistant.
        self._store[session_id].append({"role": "assistant", "content": content})  # Cette ligne ajoute la réponse à l'historique.
        self._trim(session_id)  # Cette ligne coupe l'historique si nécessaire.

    def get_recent_messages(self, session_id: str) -> List[Dict[str, str]]:  # Cette méthode retourne l'historique récent.
        return list(self._store.get(session_id, []))  # Cette ligne renvoie une copie sûre de l'historique.

    def clear(self, session_id: str) -> None:  # Cette méthode permet d'effacer une session.
        self._store.pop(session_id, None)  # Cette ligne supprime la session si elle existe.

    def _trim(self, session_id: str) -> None:  # Cette méthode limite le nombre de messages conservés.
        self._store[session_id] = self._store[session_id][-MAX_HISTORY_MESSAGES:]  # Cette ligne garde seulement les derniers messages.


memory_store = SessionMemoryStore()  # Cette ligne crée l'instance globale utilisée par l'application.
