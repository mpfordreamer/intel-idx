"""
Redis Stream Persistent Ingestion Queue & Consumer Group Manager.
Provides enterprise-grade At-Least-Once Delivery for scraped market documents.
Replaces volatile in-memory queues to ensure zero document loss during container restarts.
Supports custom stream/group parameters for isolated testing and multi-tenant streams.
"""

import json
from datetime import datetime
from typing import Any, List, Optional, Tuple
from app.schemas.event_schema import ScrapedRawDocument
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("utils.redis_stream")

STREAM_DOCUMENTS_INGEST = "stream:documents_ingest"
STREAM_DLQ = "stream:dlq_failed_documents"
STREAM_INGEST_MAXLEN = 2000
STREAM_DLQ_MAXLEN = 1000
CONSUMER_GROUP = "cg_ai_pipeline"
DEFAULT_CONSUMER_NAME = "worker_1"


async def init_stream_consumer_group(
    stream_name: str = STREAM_DOCUMENTS_INGEST,
    group_name: str = CONSUMER_GROUP,
) -> bool:
    """
    Initializes the Redis Stream and Consumer Group idempotently.
    Uses MKSTREAM=True to create the stream if it does not yet exist.
    """
    redis = await get_redis_client()
    if not redis:
        return False

    try:
        await redis.xgroup_create(
            name=stream_name,
            groupname=group_name,
            id="0",
            mkstream=True,
        )
        logger.info(f"Redis consumer group '{group_name}' initialized on stream '{stream_name}'.")
        return True
    except Exception as e:
        err_msg = str(e)
        if "BUSYGROUP" in err_msg:
            # Consumer group already exists, this is completely normal
            return True
        logger.warning(f"Error initializing Redis consumer group '{group_name}' on '{stream_name}': {e}")
        return False


async def enqueue_document_to_stream(
    doc: ScrapedRawDocument,
    stream_name: str = STREAM_DOCUMENTS_INGEST,
) -> Optional[str]:
    """
    Pushes a ScrapedRawDocument to the persistent Redis Stream.
    Returns the generated Redis message ID (e.g. '1730300000000-0').
    """
    redis = await get_redis_client()
    if not redis:
        logger.warning("Redis client unavailable; document enqueue skipped.")
        return None

    try:
        # Serialize document to JSON
        doc_data = doc.model_dump(mode="json")
        payload = json.dumps(doc_data, default=str)

        msg_id = await redis.xadd(
            stream_name,
            {
                "payload": payload,
                "ticker": doc.ticker,
                "title": doc.title[:150],
                "enqueued_at": datetime.utcnow().isoformat(),
            },
            maxlen=STREAM_INGEST_MAXLEN,
            approximate=True,
        )
        return msg_id
    except Exception as e:
        logger.error(f"Failed to enqueue document for ${doc.ticker} to stream '{stream_name}': {e}")
        return None


async def dequeue_documents_from_stream(
    consumer_name: str = DEFAULT_CONSUMER_NAME,
    count: int = 1,
    block_ms: int = 1500,
    stream_name: str = STREAM_DOCUMENTS_INGEST,
    group_name: str = CONSUMER_GROUP,
) -> List[Tuple[str, ScrapedRawDocument]]:
    """
    Reads new unacknowledged messages from the consumer group via XREADGROUP.
    Returns a list of tuples: [(message_id, ScrapedRawDocument), ...]
    """
    redis = await get_redis_client()
    if not redis:
        return []

    try:
        # Read new messages with special ID '>'
        raw_entries = await redis.xreadgroup(
            groupname=group_name,
            consumername=consumer_name,
            streams={stream_name: ">"},
            count=count,
            block=block_ms,
        )

        results: List[Tuple[str, ScrapedRawDocument]] = []
        if not raw_entries:
            return results

        for stream_k, messages in raw_entries:
            for msg_id, fields in messages:
                try:
                    payload_str = fields.get("payload")
                    if not payload_str:
                        continue
                    doc_dict = json.loads(payload_str)
                    doc = ScrapedRawDocument(**doc_dict)
                    results.append((msg_id, doc))
                except Exception as parse_err:
                    logger.error(f"Failed to parse stream message {msg_id}: {parse_err}")
                    # Move corrupted payload to DLQ immediately
                    await move_to_dlq(
                        msg_id,
                        None,
                        f"JSON parse error: {str(parse_err)}",
                        source_stream=stream_name,
                        group_name=group_name,
                    )

        return results
    except Exception as e:
        err_str = str(e)
        if "NOGROUP" in err_str:
            await init_stream_consumer_group(stream_name=stream_name, group_name=group_name)
        else:
            logger.debug(f"Redis stream dequeue error on '{stream_name}': {e}")
        return []


async def ack_document_in_stream(
    message_id: str,
    stream_name: str = STREAM_DOCUMENTS_INGEST,
    group_name: str = CONSUMER_GROUP,
) -> bool:
    """
    Acknowledges successful processing of a message in the consumer group via XACK.
    Removes the message from the Pending Entries List (PEL).
    """
    redis = await get_redis_client()
    if not redis:
        return False

    try:
        acked = await redis.xack(stream_name, group_name, message_id)
        return acked > 0
    except Exception as e:
        logger.error(f"Failed to ACK message {message_id} in '{stream_name}': {e}")
        return False


async def move_to_dlq(
    message_id: str,
    doc: Optional[ScrapedRawDocument],
    error_reason: str,
    source_stream: str = STREAM_DOCUMENTS_INGEST,
    group_name: str = CONSUMER_GROUP,
    dlq_stream: str = STREAM_DLQ,
) -> bool:
    """
    Moves a failed or corrupted document to the Dead Letter Queue (DLQ) stream
    and ACKs the original message from source_stream to prevent infinite crash loops.
    """
    redis = await get_redis_client()
    if not redis:
        return False

    try:
        dlq_payload = {
            "original_id": message_id,
            "error_reason": error_reason,
            "failed_at": datetime.utcnow().isoformat(),
        }
        if doc:
            dlq_payload["document"] = json.dumps(doc.model_dump(mode="json"), default=str)
            dlq_payload["ticker"] = doc.ticker
        else:
            dlq_payload["document"] = "{}"
            dlq_payload["ticker"] = "UNKNOWN"

        await redis.xadd(
            dlq_stream,
            dlq_payload,
            maxlen=STREAM_DLQ_MAXLEN,
            approximate=True,
        )
        await redis.xack(source_stream, group_name, message_id)
        logger.warning(f"Message {message_id} moved to DLQ ('{dlq_stream}'): {error_reason}")
        return True
    except Exception as e:
        logger.error(f"Failed to move message {message_id} to DLQ: {e}")
        return False


async def get_stream_stats(
    stream_name: str = STREAM_DOCUMENTS_INGEST,
    group_name: str = CONSUMER_GROUP,
    dlq_stream: str = STREAM_DLQ,
) -> dict[str, Any]:
    """
    Retrieves real-time statistics of the ingestion queue and DLQ.
    Used for health checks and observability dashboards.
    """
    redis = await get_redis_client()
    if not redis:
        return {"status": "redis_unavailable", "queue_length": 0, "dlq_length": 0}

    try:
        q_len = await redis.xlen(stream_name)
        dlq_len = await redis.xlen(dlq_stream)
        
        pel_count = 0
        try:
            pending = await redis.xpending(stream_name, group_name)
            pel_count = pending.get("pending", 0) if isinstance(pending, dict) else (pending[0] if pending else 0)
        except Exception:
            pass

        return {
            "status": "healthy",
            "stream_name": stream_name,
            "queue_length": q_len,
            "pending_entries": pel_count,
            "dlq_length": dlq_len,
            "consumer_group": group_name,
        }
    except Exception as e:
        logger.debug(f"Error reading stream stats for '{stream_name}': {e}")
        return {"status": "error", "error": str(e), "queue_length": 0, "dlq_length": 0}
