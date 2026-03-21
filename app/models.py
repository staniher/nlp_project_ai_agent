# Ce module définit tous les modèles de données de l'application.

from __future__ import annotations  # Cette ligne active les annotations modernes.

from typing import Optional  # Cette ligne importe le type optionnel.

from pydantic import BaseModel  # Cette ligne importe la classe de base Pydantic.
from pydantic import Field  # Cette ligne importe Field pour les valeurs par défaut.


class ToolTrace(BaseModel):
    # Ce modèle décrit l'outil réellement utilisé par l'agent.
    tool_name: Optional[str] = None  # Cette ligne stocke le nom de l'outil appelé.
    used_llm: bool = False  # Cette ligne indique si un LLM a été utilisé.
    reason: str = ""  # Cette ligne décrit brièvement pourquoi cet outil a été choisi.


class ScheduleEntry(BaseModel):
    # Ce modèle représente une ligne d'horaire de cours.
    date_label: Optional[str] = None  # Cette ligne stocke la date affichée telle qu'extraite.
    date_iso: Optional[str] = None  # Cette ligne stocke la date éventuelle au format ISO.
    course: str = ""  # Cette ligne stocke l'intitulé du cours.
    auditorium: str = "à préciser"  # Cette ligne stocke l'auditoire ou la salle.


class CalendarEvent(BaseModel):
    # Ce modèle représente un élément du calendrier académique.
    title: str = ""  # Cette ligne stocke le titre principal de l'événement.
    date_label: Optional[str] = None  # Cette ligne stocke la date affichée si disponible.
    details: Optional[str] = None  # Cette ligne stocke un détail complémentaire.


class NewsItem(BaseModel):
    # Ce modèle représente une annonce ou une actualité UAC.
    title: str = ""  # Cette ligne stocke le titre de l'annonce.
    url: Optional[str] = None  # Cette ligne stocke le lien vers l'annonce.
    excerpt: Optional[str] = None  # Cette ligne stocke un court extrait.
    date_label: Optional[str] = None  # Cette ligne stocke la date affichée si disponible.


class ExamItem(BaseModel):
    # Ce modèle représente une information liée aux examens.
    content: str = ""  # Cette ligne stocke le contenu textuel extrait.
    source: Optional[str] = None  # Cette ligne stocke la source, par exemple calendrier_academique.


class ChatRequest(BaseModel):
    # Ce modèle représente la requête envoyée par le widget.
    message: str = Field(..., min_length=1)  # Cette ligne impose un message non vide.


class ChatResponse(BaseModel):
    # Ce modèle représente la réponse complète renvoyée au frontend.
    answer: str = ""  # Cette ligne stocke la réponse textuelle principale.
    promotion: Optional[str] = None  # Cette ligne stocke la promotion détectée ou mémorisée.
    intent: str = "unknown"  # Cette ligne stocke l'intention détectée.
    mode: str = "hybrid_rules_first"  # Cette ligne stocke le mode d'exécution.

    schedule_entries: list[ScheduleEntry] = Field(default_factory=list)  # Cette ligne stocke les horaires.
    calendar_events: list[CalendarEvent] = Field(default_factory=list)  # Cette ligne stocke les événements du calendrier.
    news_items: list[NewsItem] = Field(default_factory=list)  # Cette ligne stocke les annonces.
    exam_items: list[ExamItem] = Field(default_factory=list)  # Cette ligne stocke les informations d'examens.

    tool_trace: Optional[ToolTrace] = None  # Cette ligne stocke la trace de l'outil utilisé.