"""
activity_logger.py — Centralized Terminal Activity Logging Engine.
Outputs structured, high-visibility ANSI colored activity logs directly to stdout.
Zero-overhead, zero-database pollution, no extra endpoints required.
Labels: [IP_DETECTION], [CONNECT_AI], [PROCESS_AI], [CONNECT_PLATFORM], [SCRAPER_PIPELINE].
"""

import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# ANSI Color and Formatting Codes
CYAN = "\033[96m"
PURPLE = "\033[95m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RED = "\033[91m"
MAGENTA = "\033[95m"
BRIGHT_MAGENTA = "\033[95;1m"
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

LABEL_COLORS: Dict[str, str] = {
    "[IP_DETECTION]": CYAN,
    "[CONNECT_AI]": PURPLE,
    "[PROCESS_AI]": GREEN,
    "[CONNECT_PLATFORM]": YELLOW,
    "[SCRAPER_PIPELINE]": BLUE,
    "[RAG_DETECTION]": BRIGHT_MAGENTA,
}


def log_activity(
    label: str,
    summary: str,
    details: Optional[Dict[str, Any]] = None,
    level: str = "INFO",
) -> None:
    """
    Prints a structured activity log line directly to the terminal stdout.
    
    Args:
        label: Activity category tag e.g. '[IP_DETECTION]', '[PROCESS_AI]'.
        summary: Human-readable sentence explaining the event.
        details: Optional key-value dictionary of metrics, IP, tokens, duration, etc.
        level: Severity level (INFO, WARNING, ERROR).
    """
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    color = LABEL_COLORS.get(label, RESET)
    if level == "ERROR":
        color = RED
    elif level == "WARNING":
        color = YELLOW

    detail_str = ""
    if details:
        pairs = []
        for k, v in details.items():
            if v is not None:
                pairs.append(f"{k}={v}")
        if pairs:
            detail_str = f" {DIM}|{RESET} {BOLD}{' '.join(pairs)}{RESET}"

    log_line = f"[{now_str}] {color}{BOLD}{label:<20}{RESET} {summary}{detail_str}\n"
    
    try:
        sys.stdout.write(log_line)
        sys.stdout.flush()
    except Exception:
        # Failsafe fallback in non-standard I/O environments
        print(f"[{now_str}] {label} {summary}")


def log_rag_detection(
    summary: str,
    details: Optional[Dict[str, Any]] = None,
    level: str = "INFO",
) -> None:
    """
    High-visibility stdout logger dedicated to RAG context retrieval and dossier hits.
    Displays directly in the terminal in bold bright magenta.
    """
    log_activity(
        label="[RAG_DETECTION]",
        summary=summary,
        details=details,
        level=level,
    )

