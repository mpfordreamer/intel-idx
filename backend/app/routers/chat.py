from typing import Any
from fastapi import APIRouter, status
from app.agents.chat import ChatAgentService
from app.schemas.fundamental_schema import PersonaChatRequest, PersonaChatResponse
from app.utils.logger import get_logger

logger = get_logger("routers.chat")

router = APIRouter(prefix="/api/v1", tags=["AI Chatbot & Expert Personas"])
chat_service = ChatAgentService()


@router.post(
    "/ai/chat",
    response_model=PersonaChatResponse,
    summary="Multi-Persona AI Investment & Market Intelligence Chatbot",
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/chat/message",
    response_model=PersonaChatResponse,
    summary="Interactive AI Chatbot Message Endpoint (Canonical / Alternative Alias)",
    status_code=status.HTTP_200_OK,
)
async def chat_endpoint(
    request: PersonaChatRequest,
    engine: str | None = None,
):
    """
    Clean HTTP Transport Boundary:
    Delegates multi-persona orchestration (AUTO_HERMES, Warren Buffett, Peter Lynch, Jerome Powell,
    The Fed, 30Y Veteran Trader, SMC Expert, Customer Service) and RAG context injection
    to ChatAgentService.

    Dual-Engine Support:
    Allows passing ?engine=hermes or ?engine=langgraph via query string or 'engine' in JSON body.
    """
    if engine and hasattr(request, "engine"):
        clean_eng = engine.strip().lower()
        if clean_eng in ("hermes", "langgraph", "auto"):
            request.engine = clean_eng  # type: ignore

    logger.info(f"Incoming chat request for persona '{request.persona}' | engine={request.engine}")
    return await chat_service.handle_chat_request(request)


@router.get(
    "/ai/personas",
    summary="Get catalog of available AI Expert Personas and Specializations",
    status_code=status.HTTP_200_OK,
)
async def get_available_personas():
    """
    Returns available AI expert personas, philosophies, and sample inquiries.
    """
    return chat_service.get_available_personas()

