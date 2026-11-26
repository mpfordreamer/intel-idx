import asyncio
import json
import os
from pathlib import Path
from typing import Any, Optional


def _read_json_sync(path: Path) -> Optional[Any]:
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _write_json_atomic_sync(path: Path, data: Any, indent: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f"{path.suffix}.tmp")
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=indent, ensure_ascii=False, default=str)
    os.replace(tmp_path, path)


async def read_json_async(path: Path) -> Optional[Any]:
    """Read and deserialize a JSON file off the event loop."""
    return await asyncio.to_thread(_read_json_sync, path)


async def write_json_atomic_async(path: Path, data: Any, indent: int = 2) -> None:
    """Serialize and atomically replace a JSON file off the event loop."""
    await asyncio.to_thread(_write_json_atomic_sync, path, data, indent)
