import os

os.environ["CAMPUS_MODELE"] = "demo"
from fastapi.testclient import TestClient

from app import main
from noyau import horaire
from noyau.public import Limites

client = TestClient(main.app)
SITE = {"Origin": "https://uaconline.edu.cd"}
main.assistant.couches.discard("suivi")


def setup_function():
    main.limites = Limites(minute=8)


def test_adresses_de_l_ancien_chat():
    assert client.get("/health").json()["status"] == "ok"
    assert "assistant-uac" in client.get("/static/widget.js").text
    r = client.post("/api/chat", json={"message": "Quel était le délai de réinscription ?",
                                       "session_id": "widget-session"}, headers=SITE)
    assert "21 novembre 2026" in r.json()["answer"]
    assert r.headers["access-control-allow-origin"] == SITE["Origin"]


def test_promotion_jamais_partagee_entre_visiteurs(monkeypatch):
    monkeypatch.setattr(horaire, "lire", lambda code: [("Jeudi le 24 Déc 2026", "Cours de " + code, "Kambali")])
    a = client.post("/question", json={"question": "Horaire L1GAP"}, headers=SITE).json()["reponse"]
    b = client.post("/question", json={"question": "Mon horaire ?"}, headers=SITE).json()["reponse"]
    assert "Cours de L1GAP" in a
    assert "L1GAP" not in b and "Pour quelle promotion" in b


def test_autre_site_refuse():
    assert client.post("/question", json={"question": "a"}, headers={"Origin": "https://pirate.example"}).status_code == 403


def test_limite_par_minute():
    codes = [client.post("/question", json={"question": "parking"}, headers=SITE).status_code for _ in range(9)]
    assert codes[-1] == 429 and codes[0] == 200


def test_erreur_interne_non_divulguee(monkeypatch):
    def panne(*a):
        raise RuntimeError("clé secrète")
    monkeypatch.setattr(main, "repondre", panne)
    r = client.post("/question", json={"question": "a"}, headers=SITE)
    assert r.status_code == 502 and "secrète" not in r.text


def test_aucun_document_fictif():
    assert all(p.source.startswith("https://") for p in main.assistant.index.passages)


def test_frais_sans_ia():
    r = client.post("/question", json={"question": "Combien M1 SOA va payer cette annee?"}, headers=SITE).json()
    assert "615 $" in r["reponse"] and "2026-2027" in r["reponse"]


def test_situation_personnelle_jamais_donnee():
    r = client.post("/question", json={"question": "Combien Jean Kambale a deja paye ?"}, headers=SITE).json()
    assert "personnelle" in r["reponse"] and r["sources"] == []


def test_actualite_hors_uac_ne_donne_pas_les_annonces(monkeypatch):
    from noyau import actualites
    monkeypatch.setattr(actualites, "lire", lambda page: '<a href="lecture?uacnews=9">Une annonce assez longue</a>')
    assert actualites.repondre("Cherche sur Internet les dernières nouvelles à Kinshasa") is None
    assert "Une annonce" in actualites.repondre("Quelles sont les dernières annonces ?")[0]
    assert "Une annonce" in actualites.repondre("Les actualités de l'Université de l'Assomption au Congo")[0]


def test_recherche_web_refusee_repond_quand_meme(monkeypatch):
    import types
    import anthropic
    import httpx
    from noyau.modele import Anthropic
    appels = []

    def creer(**o):
        appels.append(o)
        if "tools" in o:
            rep = httpx.Response(400, request=httpx.Request("POST", "https://x"))
            raise anthropic.BadRequestError("non", response=rep, body=None)
        return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text="Bonjour", citations=None)], stop_reason="end_turn")
    m = Anthropic.__new__(Anthropic)
    m.noms, m.client = {"petit": "x"}, types.SimpleNamespace(messages=types.SimpleNamespace(create=creer))
    assert m.chercher_web("c", "q") == ("Bonjour", [])
    assert "user_location" not in appels[0]["tools"][0]
