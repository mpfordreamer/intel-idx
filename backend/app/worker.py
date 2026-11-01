"""
Dedicated Standalone AI Document Processing Worker.
Allows decoupling the heavy LangGraph LLM inference pipeline from the FastAPI web server.
Can run as an independent Docker container service (e.g. idx_intel_worker) or background supervisor.
"""

import asyncio
import signal
import sys
from app.scheduler import _document_queue_worker
from app.utils.logger import get_logger, setup_logging

setup_logging()
logger = get_logger("app.worker")


async def run_worker():
    logger.info("Initializing IDX-Intel AI Autonomous Background Worker...")
    
    stop_event = asyncio.Event()

    def _handle_exit():
        logger.info("Received termination signal. Gracefully stopping worker...")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _handle_exit)
        except (NotImplementedError, RuntimeError):
            # Windows signal handlers fallback
            pass

    worker_task = asyncio.create_task(_document_queue_worker())

    # Wait until stop event is signaled or task completes
    try:
        await worker_task
    except asyncio.CancelledError:
        logger.info("Worker task received cancellation.")
    except Exception as e:
        logger.error(f"Worker encountered unhandled fatal exception: {e}")


def main():
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        logger.info("Worker stopped by user.")
        sys.exit(0)


if __name__ == "__main__":
    main()

