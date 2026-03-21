# Ce module expose l'application FastAPI, la page de démonstration et l'API de chat.

from pathlib import Path  # Cette ligne importe une gestion sûre des chemins de fichiers.

from fastapi import FastAPI  # Cette ligne importe la classe principale FastAPI.
from fastapi import Request  # Cette ligne importe l'objet Request.
from fastapi.middleware.cors import CORSMiddleware  # Cette ligne importe le middleware CORS.
from fastapi.responses import HTMLResponse  # Cette ligne importe la réponse HTML.
from fastapi.staticfiles import StaticFiles  # Cette ligne importe le serveur de fichiers statiques.
from fastapi.templating import Jinja2Templates  # Cette ligne importe le moteur de templates.

from app.agent import build_agent  # Cette ligne importe la fabrique d'agent.
from app.models import ChatRequest  # Cette ligne importe le modèle de requête.
from app.models import ChatResponse  # Cette ligne importe le modèle de réponse.


BASE_DIR = Path(__file__).resolve().parent  # Cette ligne calcule le dossier de l'application.
STATIC_DIR = BASE_DIR / "static"  # Cette ligne construit le chemin du dossier statique.
TEMPLATES_DIR = BASE_DIR / "templates"  # Cette ligne construit le chemin du dossier des templates.

app = FastAPI(  # Cette ligne crée l'application FastAPI.
    title="UAC Student Agent - Hybride intelligent",
    description="Agent conversationnel UAC hybride : règles d'abord, LLM en secours.",
    version="5.0.0",
)

app.add_middleware(  # Cette ligne ajoute le middleware CORS pour faciliter l'intégration du widget.
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")  # Cette ligne sert les fichiers CSS et JS.
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))  # Cette ligne configure le rendu des templates.
agent = build_agent()  # Cette ligne construit l'agent hybride partagé au démarrage.


@app.get("/", response_class=HTMLResponse)  # Cette ligne déclare la page d'accueil de démonstration.
def home(request: Request) -> HTMLResponse:  # Cette ligne définit la vue HTML.
    return templates.TemplateResponse(request, "index.html", {})  # Cette ligne renvoie la page avec le widget chargé.


@app.get("/health")  # Cette ligne déclare une route de santé simple.
def health() -> dict:  # Cette ligne définit la vue JSON de santé.
    return {"status": "ok", "mode": "hybrid_rules_first"}  # Cette ligne renvoie un statut minimal.


@app.post("/api/chat", response_model=ChatResponse)  # Cette ligne déclare l'endpoint principal du chat.
def chat(payload: ChatRequest) -> ChatResponse:  # Cette ligne définit le traitement de la requête de chat.
    try:  # Cette ligne ouvre un bloc protégé pour éviter les erreurs 500 brutes.
        return agent.run(payload)  # Cette ligne délègue le traitement complet à l'agent.
    except Exception as exc:  # Cette ligne capture toute erreur imprévue.
        return ChatResponse(  # Cette ligne renvoie une réponse API propre même en cas d'erreur interne.
            answer=f"Une erreur interne est survenue côté serveur : {exc}",
            promotion=None,
            intent="internal_error",
            mode="hybrid_rules_first",
            schedule_entries=[],
            calendar_events=[],
            news_items=[],
            exam_items=[],
            tool_trace=None,
        )
