# Ce module orchestre l'agent hybride UAC.
# Il combine des règles métier prioritaires, une mémoire courte
# et un secours LLM optionnel pour les cas ambigus.

from __future__ import annotations  # Cette ligne active des annotations modernes.

import re  # Cette ligne importe les expressions régulières.
from dataclasses import dataclass  # Cette ligne importe le décorateur dataclass.
from typing import Optional  # Cette ligne importe le type Optional.

from openai import APIError  # Cette ligne importe les erreurs API OpenAI.
from openai import OpenAI  # Cette ligne importe le client OpenAI.
from openai import RateLimitError  # Cette ligne importe l'erreur de quota OpenAI.

from app.config import OPENAI_API_KEY  # Cette ligne importe la clé API OpenAI.
from app.config import OPENAI_MODEL  # Cette ligne importe le nom du modèle.
from app.config import USE_HYBRID_LLM_FALLBACK  # Cette ligne importe l'activation du secours LLM.
from app.config import USE_OPENAI_TOOL_CALLING  # Cette ligne importe l'activation générale OpenAI.
from app.models import ChatRequest  # Cette ligne importe le modèle de requête.
from app.models import ChatResponse  # Cette ligne importe le modèle de réponse.
from app.models import ToolTrace  # Cette ligne importe le modèle de trace outil.
from app.tools.calendar_tool import calendar_lookup  # Cette ligne importe l'outil calendrier.
from app.tools.calendar_tool import exams_lookup  # Cette ligne importe l'outil examens.
from app.tools.news_tool import announcements_lookup  # Cette ligne importe l'outil annonces.
from app.tools.schedule_tool import normalize_promotion  # Cette ligne importe la normalisation promotion.
from app.tools.schedule_tool import schedule_lookup  # Cette ligne importe l'outil horaire.


# Cette constante contient les intentions reconnues.
INTENT_SCHEDULE = "schedule"  # Cette constante représente une demande d'horaire.
INTENT_CALENDAR = "calendar"  # Cette constante représente une demande de calendrier.
INTENT_ANNOUNCEMENTS = "announcements"  # Cette constante représente une demande d'annonces.
INTENT_EXAMS = "exams"  # Cette constante représente une demande liée aux examens.
INTENT_UNKNOWN = "unknown"  # Cette constante représente une demande ambiguë ou inconnue.


# Cette expression régulière détecte les promotions du type L1GI, L2GAP, M1SRI, etc.
PROMOTION_PATTERN = re.compile(
    r"\b(?:PREPA|L[123][A-Z_]+|M[12][A-Z_]+)\b",
    flags=re.IGNORECASE,
)


@dataclass
class ConversationMemory:
    # Cette classe stocke la mémoire minimale de la conversation.
    last_promotion: Optional[str] = None  # Cette ligne mémorise la dernière promotion utile.

    def update_promotion(self, promotion: Optional[str]) -> None:
        # Cette méthode met à jour la promotion mémorisée si elle existe.
        if promotion:
            self.last_promotion = promotion

    def get_last_promotion(self) -> Optional[str]:
        # Cette méthode renvoie la dernière promotion mémorisée.
        return self.last_promotion


class OpenAIMultiToolAgent:
    # Cette classe implémente un agent hybride UAC.
    # Elle priorise les règles métier, puis utilise le LLM seulement si nécessaire.

    def __init__(self, client: Optional[OpenAI] = None) -> None:
        # Cette méthode initialise l'agent.
        self.memory = ConversationMemory()  # Cette ligne crée la mémoire courte.

        # Cette ligne construit le client OpenAI seulement si le secours LLM est activé.
        if USE_OPENAI_TOOL_CALLING and USE_HYBRID_LLM_FALLBACK and OPENAI_API_KEY:
            self.client = client or OpenAI(api_key=OPENAI_API_KEY)
        else:
            self.client = None

        self.model = OPENAI_MODEL  # Cette ligne stocke le nom du modèle utilisé.

    def run(self, payload: ChatRequest) -> ChatResponse:
        # Cette méthode traite une requête utilisateur complète.
        user_message = payload.message.strip()  # Cette ligne nettoie le message utilisateur.
        normalized_message = self._normalize_text(user_message)  # Cette ligne normalise le texte.
        explicit_promotion = self._extract_promotion(user_message)  # Cette ligne tente d'extraire une promotion.
        intent = self._detect_intent(normalized_message)  # Cette ligne détecte l'intention explicite.

        # Cette ligne met à jour la mémoire dès qu'une promotion explicite est trouvée.
        if explicit_promotion:
            self.memory.update_promotion(explicit_promotion)

        # Cette branche donne la priorité absolue au calendrier académique.
        if intent == INTENT_CALENDAR:
            calendar_events = calendar_lookup()

            if calendar_events:
                lines = ["Voici le calendrier académique UAC :"]
                for event in calendar_events[:12]:
                    title = getattr(event, "title", "") or "Événement"
                    details = getattr(event, "details", None)
                    date_label = getattr(event, "date_label", None)

                    if date_label and details and details != title:
                        lines.append(f"- {date_label} | {title} | Détails : {details}")
                    elif date_label:
                        lines.append(f"- {date_label} | {title}")
                    elif details and details != title:
                        lines.append(f"- {title} | Détails : {details}")
                    else:
                        lines.append(f"- {title}")
                answer = "\n".join(lines)
            else:
                answer = "Aucun élément du calendrier académique n'a été trouvé."

            return ChatResponse(
                answer=answer,
                promotion=self.memory.get_last_promotion(),
                intent=INTENT_CALENDAR,
                mode="hybrid_rules_first",
                schedule_entries=[],
                calendar_events=calendar_events,
                news_items=[],
                exam_items=[],
                tool_trace=ToolTrace(
                    tool_name="calendar_lookup",
                    used_llm=False,
                    reason="Intention explicite calendrier détectée.",
                ),
            )

        # Cette branche donne la priorité explicite aux annonces.
        if intent == INTENT_ANNOUNCEMENTS:
            news_items = announcements_lookup()

            if news_items:
                lines = ["Voici les dernières annonces UAC trouvées :"]
                for item in news_items[:8]:
                    title = getattr(item, "title", "") or "Annonce"
                    url = getattr(item, "url", None)
                    excerpt = getattr(item, "excerpt", None)

                    if url and excerpt:
                        lines.append(f"- {title} ({url}) | Résumé : {excerpt}")
                    elif url:
                        lines.append(f"- {title} ({url})")
                    else:
                        lines.append(f"- {title}")
                answer = "\n".join(lines)
            else:
                answer = "Aucune annonce récente n'a été trouvée."

            return ChatResponse(
                answer=answer,
                promotion=self.memory.get_last_promotion(),
                intent=INTENT_ANNOUNCEMENTS,
                mode="hybrid_rules_first",
                schedule_entries=[],
                calendar_events=[],
                news_items=news_items,
                exam_items=[],
                tool_trace=ToolTrace(
                    tool_name="announcements_lookup",
                    used_llm=False,
                    reason="Intention explicite annonces détectée.",
                ),
            )

        # Cette branche donne la priorité explicite aux examens.
        if intent == INTENT_EXAMS:
            exam_items = exams_lookup()

            if exam_items:
                lines = ["Voici les informations d'examens trouvées dans le calendrier académique :"]
                for item in exam_items[:12]:
                    content = getattr(item, "content", "") or "Information d'examen"
                    lines.append(f"- {content}")
                answer = "\n".join(lines)
            else:
                answer = "Aucune information récente sur les examens n'a été trouvée."

            return ChatResponse(
                answer=answer,
                promotion=self.memory.get_last_promotion(),
                intent=INTENT_EXAMS,
                mode="hybrid_rules_first",
                schedule_entries=[],
                calendar_events=[],
                news_items=[],
                exam_items=exam_items,
                tool_trace=ToolTrace(
                    tool_name="exams_lookup",
                    used_llm=False,
                    reason="Intention explicite examens détectée.",
                ),
            )

        # Cette branche traite les horaires.
        if intent == INTENT_SCHEDULE:
            # Cette ligne utilise la promotion explicite si présente, sinon la mémoire.
            promotion = explicit_promotion or self.memory.get_last_promotion()

            # Cette condition demande une précision si aucune promotion n'est disponible.
            if not promotion:
                return ChatResponse(
                    answer="Veuillez préciser votre promotion, par exemple L1GI, L2GI, L3GI, M1SRI, etc.",
                    promotion=None,
                    intent=INTENT_SCHEDULE,
                    mode="hybrid_rules_first",
                    schedule_entries=[],
                    calendar_events=[],
                    news_items=[],
                    exam_items=[],
                    tool_trace=ToolTrace(
                        tool_name="schedule_lookup",
                        used_llm=False,
                        reason="Intention horaire détectée mais promotion absente.",
                    ),
                )

            # Cette ligne met à jour la mémoire avec la promotion finale utilisée.
            self.memory.update_promotion(promotion)

            # Cette ligne appelle l'outil horaire.
            schedule_entries = schedule_lookup(
                promotion=promotion,
                query_text=user_message,
            )

            # Cette ligne construit un résumé texte simple.
            if schedule_entries:
                first_label = self._build_schedule_summary_header(promotion, user_message)
                lines = [first_label]
                for entry in schedule_entries[:10]:
                    date_text = getattr(entry, "date_label", "Date à préciser")
                    course_text = getattr(entry, "course", "Cours à préciser")
                    room_text = getattr(entry, "auditorium", "à préciser")
                    lines.append(f"- {date_text} : {course_text} | Auditoire : {room_text}")
                answer = "\n".join(lines)
            else:
                answer = f"Aucun horaire n'a été trouvé pour {promotion} avec ce filtre."

            return ChatResponse(
                answer=answer,
                promotion=promotion,
                intent=INTENT_SCHEDULE,
                mode="hybrid_rules_first",
                schedule_entries=schedule_entries,
                calendar_events=[],
                news_items=[],
                exam_items=[],
                tool_trace=ToolTrace(
                    tool_name="schedule_lookup",
                    used_llm=False,
                    reason="Intention horaire détectée.",
                ),
            )

        # Cette branche ne passe au LLM que si le secours est activé et disponible.
        if self.client is not None:
            llm_response = self._run_llm_fallback(user_message)
            if llm_response is not None:
                return llm_response

        # Cette ligne renvoie une réponse par défaut si rien n'est compris.
        return ChatResponse(
            answer=(
                "Je peux vous aider pour les horaires, le calendrier académique, "
                "les annonces et les examens. Reformulez votre demande si nécessaire."
            ),
            promotion=self.memory.get_last_promotion(),
            intent=INTENT_UNKNOWN,
            mode="hybrid_rules_first",
            schedule_entries=[],
            calendar_events=[],
            news_items=[],
            exam_items=[],
            tool_trace=ToolTrace(
                tool_name=None,
                used_llm=False,
                reason="Aucune intention métier claire détectée.",
            ),
        )

    def _run_llm_fallback(self, user_message: str) -> Optional[ChatResponse]:
        # Cette méthode appelle le LLM seulement pour les demandes ambiguës.
        try:
            response = self.client.responses.create(
                model=self.model,
                input=[
                    {
                        "role": "system",
                        "content": (
                            "Tu es un assistant universitaire UAC. "
                            "Réponds brièvement, en français, sans inventer d'horaires. "
                            "Si la demande concerne horaires, calendrier, annonces ou examens, "
                            "invite l'utilisateur à formuler plus précisément sa demande."
                        ),
                    },
                    {
                        "role": "user",
                        "content": user_message,
                    },
                ],
            )

            # Cette ligne extrait le texte final de façon robuste.
            answer_text = getattr(response, "output_text", None)
            if not answer_text:
                answer_text = "Je n'ai pas pu produire une réponse utile pour cette demande."

            return ChatResponse(
                answer=answer_text,
                promotion=self.memory.get_last_promotion(),
                intent=INTENT_UNKNOWN,
                mode="hybrid_llm_fallback",
                schedule_entries=[],
                calendar_events=[],
                news_items=[],
                exam_items=[],
                tool_trace=ToolTrace(
                    tool_name=None,
                    used_llm=True,
                    reason="Demande ambiguë traitée par le secours LLM.",
                ),
            )

        except RateLimitError:
            return ChatResponse(
                answer=(
                    "Le secours LLM est indisponible pour le moment "
                    "car le quota API côté serveur est insuffisant."
                ),
                promotion=self.memory.get_last_promotion(),
                intent="quota_error",
                mode="hybrid_llm_fallback",
                schedule_entries=[],
                calendar_events=[],
                news_items=[],
                exam_items=[],
                tool_trace=ToolTrace(
                    tool_name=None,
                    used_llm=True,
                    reason="Erreur de quota OpenAI.",
                ),
            )

        except APIError:
            return ChatResponse(
                answer="Le secours LLM a rencontré une erreur API. Réessaie plus tard.",
                promotion=self.memory.get_last_promotion(),
                intent="api_error",
                mode="hybrid_llm_fallback",
                schedule_entries=[],
                calendar_events=[],
                news_items=[],
                exam_items=[],
                tool_trace=ToolTrace(
                    tool_name=None,
                    used_llm=True,
                    reason="Erreur API OpenAI.",
                ),
            )

        except Exception:
            return ChatResponse(
                answer="Le secours LLM a rencontré une erreur inattendue.",
                promotion=self.memory.get_last_promotion(),
                intent="internal_error",
                mode="hybrid_llm_fallback",
                schedule_entries=[],
                calendar_events=[],
                news_items=[],
                exam_items=[],
                tool_trace=ToolTrace(
                    tool_name=None,
                    used_llm=True,
                    reason="Erreur inattendue lors du secours LLM.",
                ),
            )

    def _detect_intent(self, normalized_message: str) -> str:
        # Cette méthode détecte l'intention explicite de l'utilisateur.
        text = normalized_message  # Cette ligne raccourcit la variable locale.

        # Cette règle donne la priorité absolue au calendrier.
        if "calendrier academique" in text or "calendrier" in text:
            return INTENT_CALENDAR

        # Cette règle détecte les annonces et actualités.
        if "annonce" in text or "annonces" in text or "actualite" in text or "actualites" in text or "news" in text:
            return INTENT_ANNOUNCEMENTS

        # Cette règle détecte les examens et informations apparentées.
        if (
            "examen" in text
            or "examens" in text
            or "jury" in text
            or "jurys" in text
            or "rattrapage" in text
            or "rattrapages" in text
            or "deliberation" in text
            or "proclamation" in text
            or "enrolement" in text
        ):
            return INTENT_EXAMS

        # Cette règle détecte les horaires et activités de cours.
        if (
            "horaire" in text
            or "horaires" in text
            or "cours" in text
            or "activite" in text
            or "activites" in text
            or "demain" in text
            or "aujourd hui" in text
            or "aujourdhui" in text
            or "cette semaine" in text
            or "semaine" in text
        ):
            return INTENT_SCHEDULE

        # Cette ligne marque le cas ambigu.
        return INTENT_UNKNOWN

    def _extract_promotion(self, raw_message: str) -> Optional[str]:
        # Cette méthode extrait une promotion du message utilisateur.
        match = PROMOTION_PATTERN.search(raw_message.upper())
        if not match:
            return None
        return normalize_promotion(match.group(0))

    def _normalize_text(self, text: str) -> str:
        # Cette méthode normalise grossièrement le texte pour les règles.
        normalized = text.lower().strip()
        normalized = normalized.replace("é", "e")
        normalized = normalized.replace("è", "e")
        normalized = normalized.replace("ê", "e")
        normalized = normalized.replace("à", "a")
        normalized = normalized.replace("â", "a")
        normalized = normalized.replace("ù", "u")
        normalized = normalized.replace("û", "u")
        normalized = normalized.replace("î", "i")
        normalized = normalized.replace("ï", "i")
        normalized = normalized.replace("ô", "o")
        normalized = normalized.replace("ç", "c")
        normalized = normalized.replace("'", " ")
        normalized = normalized.replace("’", " ")
        normalized = re.sub(r"\s+", " ", normalized)
        return normalized

    def _build_schedule_summary_header(self, promotion: str, user_message: str) -> str:
        # Cette méthode construit l'en-tête textuel de la réponse horaire.
        normalized = self._normalize_text(user_message)

        if "demain" in normalized:
            return f"Voici l'activité de demain trouvée pour {promotion}."
        if "aujourd hui" in normalized or "aujourdhui" in normalized:
            return f"Voici l'activité d'aujourd'hui trouvée pour {promotion}."
        if "cette semaine" in normalized or "semaine" in normalized:
            return f"Voici l'horaire trouvé pour {promotion} cette semaine."
        return f"Voici l'horaire trouvé pour {promotion}."


def build_agent() -> OpenAIMultiToolAgent:
    # Cette fonction construit l'agent principal de l'application.
    # Cette version hybride peut fonctionner même sans clé OpenAI.
    return OpenAIMultiToolAgent()