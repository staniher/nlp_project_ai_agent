"""Le serveur de l'assistant UAC. Commande de démarrage inchangée : uvicorn app.main:app

Les adresses de l'ancien chat sont conservées (/static/widget.js, /api/chat, /health) :
le site n'a rien à modifier. Aucune mémoire n'est partagée entre les visiteurs.
"""
import json
import logging
import os
from pathlib import Path

# Le fournisseur est choisi d'après la clé présente. Sans clé, l'assistant ne rédige pas :
# il recopie le passage officiel le plus proche, ou dit qu'il ne trouve pas.
if not os.getenv("CAMPUS_MODELE"):
    os.environ["CAMPUS_MODELE"] = ("anthropic" if os.getenv("ANTHROPIC_API_KEY", "").strip()
                                   else "openai" if os.getenv("OPENAI_API_KEY", "").strip() else "demo")

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from noyau import systeme
from noyau.public import CONTACT, Limites, creer_assistant, repondre

ICI = Path(__file__).resolve().parent
ORIGINES = os.getenv("ORIGINES", "https://uaconline.edu.cd,https://www.uaconline.edu.cd,https://student.uaconline.edu.cd").split(",")
MODE = {"demo": "passages officiels, sans IA"}.get(os.environ["CAMPUS_MODELE"], os.environ["CAMPUS_MODELE"])

app = FastAPI(title="Assistant UAC", version="6.0.0", docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=ORIGINES, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type"])
app.mount("/static", StaticFiles(directory=ICI / "static"), name="static")
assistant, limites = creer_assistant(), Limites()


@app.get("/", response_class=HTMLResponse)
def accueil():
    return (ICI / "templates" / "index.html").read_text(encoding="utf-8")


@app.get("/health")
@app.get("/sante")
def sante():
    return {"status": "ok", "mode": MODE, "documents": len({p.source for p in assistant.index.passages})}


@app.get("/liaison")
def liaison(request: Request):
    """À ouvrir après l'installation sur ExtraHoster : dit quelle base répond."""
    if refus := limites.refuser("liaison"):
        return JSONResponse({"liaison": refus}, 429)
    return systeme.etat()


async def traiter(request: Request, champ: str):
    """(texte, sources, code HTTP)"""
    origine = request.headers.get("origin")
    if origine and origine not in ORIGINES and origine.split("//")[-1] != request.headers.get("host"):
        return "Accès refusé.", [], 403
    corps = await request.body()
    try:
        if len(corps) > 10000:
            raise ValueError
        donnees = json.loads(corps)
        question, jeton = donnees[champ].strip(), donnees.get("jeton")
        if not question:
            raise ValueError
        jeton = jeton if isinstance(jeton, str) and len(jeton) < 1000 else None
    except (AttributeError, KeyError, TypeError, ValueError):
        return "Question invalide.", [], 400
    adresse = request.headers.get("x-forwarded-for", request.client.host if request.client else "?")
    if refus := limites.refuser(adresse.split(",")[0].strip()):
        return refus, [], 429
    try:
        texte, sources = await run_in_threadpool(repondre, assistant, question, jeton)
        return texte, sources, 200
    except Exception:
        logging.exception("échec de la réponse")          # le détail reste dans les journaux du serveur
        return f"L'assistant est indisponible. Écrivez à {CONTACT}.", [], 502


@app.post("/question")
async def question(request: Request):
    texte, sources, code = await traiter(request, "question")
    return JSONResponse({"reponse": texte, "sources": sources} if code == 200 else {"erreur": texte}, code)


@app.post("/api/chat")
async def ancien_chat(request: Request):
    """Format de l'ancien widget, encore présent dans le cache de certains navigateurs."""
    texte, sources, _ = await traiter(request, "message")
    return {"answer": texte + "".join(f"\nSource : {s}" for s in sources)}
