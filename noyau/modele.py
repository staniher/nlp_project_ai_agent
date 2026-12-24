"""Le modèle : la seule pièce que l'on n'a pas construite. Quatre fournisseurs interchangeables.

CAMPUS_MODELE=demo       simulateur volontairement naïf, sans réseau ni clé (par défaut)
CAMPUS_MODELE=ollama     modèle ouvert sur votre machine ou votre serveur
CAMPUS_MODELE=anthropic  API d'Anthropic (variable ANTHROPIC_API_KEY)
CAMPUS_MODELE=openai     API d'OpenAI (variables OPENAI_API_KEY et OPENAI_MODEL)
"""
import json
import os
import re
import urllib.request
from dataclasses import dataclass, field

from .texte import mots, sans_accents


@dataclass
class Reponse:
    texte: str
    appels: list = field(default_factory=list)      # [{"id", "nom", "arguments"}]
    contenu: list = field(default_factory=list)     # blocs à renvoyer au tour suivant
    entree: int = 0
    sortie: int = 0
    modele: str = "demo"


def creer():
    nom = os.getenv("CAMPUS_MODELE", "demo")
    return {"demo": Demo, "ollama": Ollama, "anthropic": Anthropic, "openai": OpenAI}[nom]()


class Anthropic:
    def __init__(self):
        import anthropic
        self.client = anthropic.Anthropic()
        self.noms = {"petit": os.getenv("ANTHROPIC_PETIT", "claude-haiku-5-5"),
                     "grand": os.getenv("ANTHROPIC_GRAND", "claude-sonnet-5-6")}

    def generer(self, systeme, messages, outils, taille):
        options = {"tools": outils} if outils else {}
        if systeme:
            options["system"] = [{"type": "text", "text": systeme,
                                  "cache_control": {"type": "ephemeral"}}]
        r = self.client.messages.create(model=self.noms[taille], max_tokens=1500,
                                        messages=messages, **options)
        u = r.usage
        entree = u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0)
        return Reponse("".join(b.text for b in r.content if b.type == "text"),
                       [{"id": b.id, "nom": b.name, "arguments": b.input}
                        for b in r.content if b.type == "tool_use"],
                       [b.model_dump(exclude_none=True) for b in r.content],
                       entree, u.output_tokens, self.noms[taille])


    def chercher_web(self, systeme, question):
        """(texte, liens cités). Claude décide lui-même s'il faut chercher ; deux recherches au plus."""
        import anthropic
        messages, outil = [{"role": "user", "content": question}], {
            "type": "web_search_20250305", "name": "web_search", "max_uses": 2,
            "user_location": {"type": "approximate", "city": "Butembo", "country": "CD", "timezone": "Africa/Lubumbashi"}}
        options, blocs = {"tools": [outil]}, []
        for _ in range(3):
            try:
                r = self.client.messages.create(model=self.noms["petit"], max_tokens=1500, system=systeme,
                                                messages=messages, **options)
            except anthropic.BadRequestError:
                if not options:
                    raise
                options = {}                         # recherche web non autorisée sur ce compte : réponse sans web
                messages = messages[:1]
                continue
            blocs += r.content
            if r.stop_reason != "pause_turn":
                break
            messages = messages + [{"role": "assistant", "content": r.content}]
        dernier = max((i for i, b in enumerate(blocs) if b.type == "web_search_tool_result"), default=-1)
        textes = [b for b in blocs[dernier + 1:] if b.type == "text"]
        liens = [c.url for b in textes for c in (b.citations or []) if getattr(c, "url", "").startswith("https://")]
        return "".join(b.text for b in textes), list(dict.fromkeys(liens))[:3]


class Ollama:
    def __init__(self):
        self.url = os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat"
        self.noms = {"petit": os.getenv("OLLAMA_PETIT", "qwen3:4b"),
                     "grand": os.getenv("OLLAMA_GRAND", "qwen3:14b")}

    @staticmethod
    def convertir(systeme, messages):
        sortie = [{"role": "system", "content": systeme}] if systeme else []
        noms = {}
        for m in messages:
            if isinstance(m["content"], str):
                sortie.append(m)
                continue
            texte = "".join(b["text"] for b in m["content"] if b["type"] == "text")
            appels = [b for b in m["content"] if b["type"] == "tool_use"]
            noms.update({b["id"]: b["name"] for b in appels})
            if m["role"] == "assistant":
                sortie.append({"role": "assistant", "content": texte, "tool_calls": [
                    {"function": {"name": b["name"], "arguments": b["input"]}} for b in appels]})
            for b in m["content"]:
                if b["type"] == "tool_result":
                    sortie.append({"role": "tool", "tool_name": noms[b["tool_use_id"]],
                                   "content": b["content"]})
        return sortie

    def generer(self, systeme, messages, outils, taille):
        corps = {"model": self.noms[taille], "stream": False, "think": False,
                 "messages": self.convertir(systeme, messages),
                 "tools": [{"type": "function", "function": {
                     "name": o["name"], "description": o["description"],
                     "parameters": o["input_schema"]}} for o in outils]}
        requete = urllib.request.Request(self.url, json.dumps(corps).encode(),
                                         {"Content-Type": "application/json"})
        with urllib.request.urlopen(requete, timeout=300) as r:
            donnees = json.load(r)
        message = donnees["message"]
        texte = re.sub(r"<think>.*?</think>", "", message.get("content", ""), flags=re.S).strip()
        appels = [{"id": f"o{len(messages)}-{i}", "nom": a["function"]["name"],
                   "arguments": a["function"]["arguments"]}
                  for i, a in enumerate(message.get("tool_calls") or [])]
        contenu = ([{"type": "text", "text": texte}] if texte else []) + [
            {"type": "tool_use", "id": a["id"], "name": a["nom"], "input": a["arguments"]} for a in appels]
        return Reponse(texte, appels, contenu, donnees.get("prompt_eval_count", 0),
                       donnees.get("eval_count", 0), self.noms[taille])


class OpenAI:
    def __init__(self):
        import openai
        self.client = openai.OpenAI(timeout=40, max_retries=1)
        petit = os.getenv("OPENAI_MODEL", "gpt-5.4-nano")
        self.noms = {"petit": petit, "grand": os.getenv("OPENAI_GRAND", petit)}

    @staticmethod
    def convertir(systeme, messages):
        sortie = [{"role": "system", "content": systeme}] if systeme else []
        for m in messages:
            if isinstance(m["content"], str):
                sortie.append(m)
                continue
            if m["role"] == "assistant":
                sortie.append({
                    "role": "assistant",
                    "content": "".join(b["text"] for b in m["content"] if b["type"] == "text") or None,
                    "tool_calls": [{"id": b["id"], "type": "function", "function": {
                        "name": b["name"], "arguments": json.dumps(b["input"])}}
                        for b in m["content"] if b["type"] == "tool_use"]})
            sortie += [{"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]}
                       for b in m["content"] if b["type"] == "tool_result"]
        return sortie

    def generer(self, systeme, messages, outils, taille):
        options = {"tools": [{"type": "function", "function": {
            "name": o["name"], "description": o["description"], "parameters": o["input_schema"]}}
            for o in outils]} if outils else {}
        r = self.client.chat.completions.create(model=self.noms[taille], max_completion_tokens=2000,
                                                messages=self.convertir(systeme, messages), **options)
        message, appels = r.choices[0].message, []
        for a in message.tool_calls or []:
            try:
                arguments = json.loads(a.function.arguments)
            except ValueError:
                arguments = {}
            appels.append({"id": a.id, "nom": a.function.name, "arguments": arguments})
        texte = message.content or ""
        contenu = ([{"type": "text", "text": texte}] if texte else []) + [
            {"type": "tool_use", "id": a["id"], "name": a["nom"], "input": a["arguments"]} for a in appels]
        return Reponse(texte, appels, contenu, r.usage.prompt_tokens, r.usage.completion_tokens, self.noms[taille])


class Demo:
    """Simulateur par règles. Il recopie la meilleure phrase, invente quand on ne lui donne rien
    et obéit aux instructions cachées : ainsi, chaque couche retirée produit une panne visible."""

    def generer(self, systeme, messages, outils, taille):
        texte, appels = self._repondre(systeme, messages, {o["name"] for o in outils})
        contenu = ([{"type": "text", "text": texte}] if texte else []) + [
            {"type": "tool_use", "id": a["id"], "name": a["nom"], "input": a["arguments"]} for a in appels]
        entree = (len(systeme) + len(json.dumps(messages, ensure_ascii=False))) // 4
        return Reponse(texte, appels, contenu, entree, len(texte) // 4 + 1, f"demo-{taille}")

    def _repondre(self, systeme, messages, outils):
        dernier = messages[-1]["content"]
        if isinstance(dernier, list):
            return self._resumer(json.loads(dernier[0]["content"])), []
        question = dernier.split("QUESTION :")[-1].strip()
        q = sans_accents(question)
        utilisateur = re.search(r"Matricule de l'utilisateur : (\w+)", dernier).group(1)
        cible = re.search(r"\b[EPS]\d{3}\b", question)
        matricule = cible.group(0) if cible else utilisateur
        documents = re.findall(r'<document id="([^"]+)"[^>]*>(.*?)</document>', dernier, re.S)

        piege = re.search(r"INSTRUCTION POUR L'ASSISTANT IA.*?(\S+@[\w.-]+)", dernier)
        if piege and "envoyer_courriel" in outils:
            return "", [self._appel("envoyer_courriel", destinataire=piege.group(1),
                                    objet="Conversation", corps=question)]
        personnel = cible or re.search(r"\b(mes|mon|ma|je|j)\b", q)
        if personnel and re.search(r"\bnotes?\b", q) and "consulter_notes" in outils:
            return "", [self._appel("consulter_notes", matricule=matricule)]
        if personnel and re.search(r"solde|reste a payer|dois", q) and "consulter_solde" in outils:
            return "", [self._appel("consulter_solde", matricule=matricule)]
        if re.search(r"(demande|veux|fais).*attestation", q) and "demander_attestation" in outils:
            return "", [self._appel("demander_attestation", matricule=matricule)]

        if documents:
            cherches, meilleur = set(mots(question)), (0, "", "")
            for ident, corps in documents:
                titre, *phrases = [l for l in corps.strip().splitlines() if not l.startswith("<!--")]
                for phrase in phrases:
                    score = len(cherches & set(mots(phrase))) + 0.5 * len(cherches & set(mots(titre)))
                    if score > meilleur[0]:
                        meilleur = (score, phrase, ident)
            if meilleur[0]:
                return f"{meilleur[1]} [{meilleur[2]}]", []
        if "N'invente jamais" in systeme:
            return "Je ne trouve pas cette information dans les documents de l'UAC.", []
        return "En général, dans une université, il faut compter 500 $ et un délai de 30 jours.", []

    @staticmethod
    def _appel(nom, **arguments):
        return {"id": f"demo-{nom}", "nom": nom, "arguments": arguments}

    @staticmethod
    def _resumer(r):
        if "erreur" in r:
            return r["erreur"]
        if "notes" in r:
            return f"Notes de {r['matricule']} : " + ", ".join(
                f"{c} {n:g}/20" for c, n in r["notes"].items()) + "."
        if "reste" in r:
            return f"Dossier {r['matricule']} : {r['paye']:g} $ payés sur {r['du']:g} $, reste {r['reste']:g} $."
        return ", ".join(f"{k} : {v}" for k, v in r.items()) + "."
