import time
from typing import Any
from fastapi import APIRouter, Request, status
from app.agents.chat import ChatAgentService
from app.schemas.fundamental_schema import PersonaChatRequest, PersonaChatResponse
from app.services.rag_knowledge_service import RAGKnowledgeService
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
    raw_req: Request,
    engine: str | None = None,
):
    """
    Clean HTTP Transport Boundary:
    Delegates multi-persona orchestration and RAG context injection
    to ChatAgentService.
    Captures client IP, latency, and logs structured telemetry to terminal.
    """
    start_time = time.perf_counter()
    client_ip = (
        raw_req.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or getattr(raw_req.client, "host", "unknown")
    )

    if engine and hasattr(request, "engine"):
        clean_eng = engine.strip().lower()
        if clean_eng in ("hermes", "langgraph", "auto"):
            request.engine = clean_eng  # type: ignore

    logger.info(
        f"🌐 [CLIENT IP ACCESS] IP: {client_ip} | Endpoint: {raw_req.url.path} | "
        f"Persona: {request.persona} | MsgLen: {len(request.message or '')} chars"
    )

    response = await chat_service.handle_chat_request(request)
    duration = round(time.perf_counter() - start_time, 2)
    logger.info(
        f"🏁 [CLIENT IP COMPLETE] IP: {client_ip} | Total Latency: {duration}s | "
        f"Status: OK | ReplyLen: {len(response.reply or '')} chars"
    )
    return response


@router.get(
    "/ai/chat/history",
    summary="Get active 15-minute multi-turn chat history for a browser session",
    status_code=status.HTTP_200_OK,
)
async def get_chat_history(
    session_id: str,
    limit: int = 20,
):
    return await chat_service.get_session_history(session_id=session_id, limit=limit)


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


@router.get(
    "/ai/rag/status",
    summary="Get status and document count of the Qdrant Vector Database RAG Knowledge Base",
    status_code=status.HTTP_200_OK,
)
async def get_rag_status():
    """
    Returns the real-time operational status, storage path, embedding model,
    and indexed document count of the Qdrant Vector Database RAG Knowledge Base.
    """
    return RAGKnowledgeService.get_status()

