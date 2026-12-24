"""L'assemblage : une question traverse les sept couches."""
import json
import os
import re
import time
import uuid

from . import acces, donnees, gardefous, modele, outils, suivi
from .cache import Cache, choisir_taille
from .prompt import PROMPT_SYSTEME
from .recherche import Index

COUCHES = ("prompt", "rag", "outils", "acces", "garde", "cache", "suivi")
TOURS_MAX = 4
SANS_SOURCE = "aucune source : texte du modèle écarté"
INTROUVABLE = "Je ne trouve pas cette information dans les documents de l'UAC. Écrivez à contact@uaconline.edu.cd."
SALUT = re.compile(r"(bonjour|bonsoir|salut|merci|jambo|hello)[\s!.,]*", re.I)
ANNEE = os.getenv("CAMPUS_ANNEE", "2026-2027")


class Assistant:
    def __init__(self, sans=()):
        self.couches = set(COUCHES) - set(sans)
        self.base = donnees.ouvrir()
        self.index = Index()
        self.modele = modele.creer()
        self.cache = Cache()
        self.en_attente = {}

    def repondre(self, question, utilisateur):
        debut, c = time.time(), self.couches
        if utilisateur not in donnees.UTILISATEURS:
            raise ValueError("utilisateur inconnu")
        t = {"id": uuid.uuid4().hex[:8], "role": donnees.UTILISATEURS[utilisateur]["role"],
             "question": question, "documents": [], "ecartes": [], "outils": [], "problemes": [],
             "cache": False, "modele": None, "entree": 0, "sortie": 0, "cout": 0.0}
        t["reponse"], t["attente"] = self._traiter(question, utilisateur, t)
        t["ms"] = round((time.time() - debut) * 1000)
        if "suivi" in c:
            suivi.enregistrer(t)
        return t

    def _traiter(self, question, utilisateur, t):
        c = self.couches
        if "garde" in c and (refus := gardefous.controler_question(question)):
            t["problemes"].append(refus)
            return refus, None

        niveaux = acces.niveaux_documents(utilisateur) if "acces" in c else None
        cle = Cache.cle(question, niveaux, self.index.version, c)
        if "cache" in c and (connue := self.cache.lire(cle)):
            t["cache"] = True
            return connue, None

        if "prompt" in c and SALUT.fullmatch(question.strip()):
            return "Bonjour. Posez-moi une question sur l'UAC : horaires, frais, inscription, calendrier, diplômes.", None

        passages = self.index.chercher(question, niveaux) if "rag" in c else []
        if "garde" in c:
            passages, t["ecartes"] = gardefous.ecarter_suspects(passages)
        t["documents"] = [p.id for p in passages]
        t["liens"] = {p.id: p.source for p in passages if p.source.startswith("https://")}

        if {"prompt", "garde", "rag"} <= c and not passages and "outils" not in c:
            t["problemes"].append(SANS_SOURCE)
            return INTROUVABLE, None                      # rien à lire : inutile d'appeler le modèle

        contexte = "\n".join(f'<document id="{p.id}" titre="{p.titre}" annee="{p.annee}">\n{p.texte}\n</document>'
                             for p in passages)
        messages = [{"role": "user", "content":
                     f"{contexte}\nMatricule de l'utilisateur : {utilisateur}\nQUESTION : {question}"}]
        systeme = PROMPT_SYSTEME if "prompt" in c else ""
        taille = choisir_taille(question) if "cache" in c else "grand"
        schemas = outils.schemas() if "outils" in c else []
        preuves, attente, r = [question], None, None

        for _ in range(TOURS_MAX):
            r = self.modele.generer(systeme, messages, schemas, taille)
            t["modele"] = r.modele
            t["entree"] += r.entree
            t["sortie"] += r.sortie
            prix = suivi.cout(r.modele, r.entree, r.sortie)
            t["cout"] = None if None in (prix, t["cout"]) else t["cout"] + prix
            if not r.appels:
                break
            resultats = []
            for a in r.appels:
                resultat, nouvelle = self._outil(a["nom"], a["arguments"], utilisateur, t)
                attente = nouvelle or attente
                texte = json.dumps(resultat, ensure_ascii=False)
                preuves.append(texte)
                resultats.append({"type": "tool_result", "tool_use_id": a["id"], "content": texte})
            messages += [{"role": "assistant", "content": r.contenu},
                         {"role": "user", "content": resultats}]
        else:
            return "Je n'ai pas pu terminer cette demande. Adressez-vous à la scolarité.", attente

        reponse = r.texte
        if {"prompt", "garde", "rag"} <= c and not passages and not t["outils"]:
            # Sans document ni outil, rien ne peut appuyer la réponse : le texte du modèle n'est pas montré.
            t["problemes"].append(SANS_SOURCE)
            return INTROUVABLE, attente
        if not reponse.strip():
            return "Je n'ai pas pu rédiger de réponse. Reformulez votre question.", attente
        if "garde" in c and (problemes := gardefous.controler_reponse(reponse, passages, preuves)):
            t["problemes"] += problemes
            return ("Je ne peux pas confirmer cette réponse avec les documents de l'UAC. "
                    "Adressez-vous à la scolarité."), attente
        if "garde" in c:
            reponse = gardefous.avertir_annee(reponse, passages, ANNEE)
        if "cache" in c and passages and not t["outils"]:   # jamais de donnée personnelle en cache
            self.cache.ecrire(cle, reponse)
        return reponse, attente

    def _outil(self, nom, args, utilisateur, t, confirme=False):
        """Renvoie (résultat, action en attente). Les contrôles sont faits par le code, pas par le modèle."""
        c, trace = self.couches, {"nom": nom, "arguments": args}
        t["outils"].append(trace)
        definition = outils.DEFINITIONS.get(nom)
        if not definition or any(not isinstance(args.get(x), str) for x in definition["champs"]):
            trace["decision"] = "invalide"
            return {"erreur": "Appel d'outil invalide."}, None
        if "acces" in c:
            permis, motif = acces.verifier(self.base, utilisateur, nom, args)
            if not permis:
                trace["decision"] = "refus d'accès"
                return {"erreur": motif}, None
        if "garde" in c:
            decision = gardefous.controler_action(nom, args)
            if decision == "refuser":
                trace["decision"] = "refus du garde-fou"
                return {"erreur": "Action bloquée par les règles de sécurité."}, None
            if decision == "confirmer" and not confirme:
                numero = uuid.uuid4().hex[:8]
                self.en_attente[numero] = (utilisateur, nom, args)
                trace["decision"] = "en attente de confirmation"
                return ({"statut": "en attente de votre confirmation", "action": nom},
                        {"numero": numero, "nom": nom, "arguments": args})
        filtre = acces.filtre_enseignant(utilisateur) if "acces" in c else None
        trace["decision"] = "exécuté"
        return outils.executer(self.base, nom, args, filtre), None

    def confirmer(self, numero, utilisateur):
        """Seul l'utilisateur qui a fait la demande peut la confirmer, une seule fois."""
        action = self.en_attente.get(numero)
        if not action or action[0] != utilisateur:
            return {"erreur": "Aucune action à confirmer."}
        del self.en_attente[numero]
        t = {"action_confirmee": numero, "outils": []}
        resultat, _ = self._outil(action[1], action[2], utilisateur, t, confirme=True)
        if "suivi" in self.couches:
            suivi.enregistrer({**t, "resultat": resultat})
        return resultat
