"""Compare one Hermes agent (A) with a team of four sub-agents (B) on the same saved input.

Usage: python -m scripts.hermes_team_compare --feature advisor|gold --pairs 5
Every run spends AI quota. No message is sent, and no page result or evaluation ticket is written.
"""

import argparse
import asyncio
import json
import random
import re
import time
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional, Tuple

from app.services.hermes import run_team
from app.services.macro_advisor_service import (
    ADVISOR_SPECIALISTS,
    MacroAdvisorService,
    is_complete_advisor_verdict,
)
from app.services.market_digest_service import unsupported_numbers
from app.services.xau_service import GOLD_SPECIALISTS, XAUService, is_complete_gold_verdict

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "cache" / "hermes_team_compare"
LABELS = {"advisor": "Macro Advisor", "gold": "Gold Analysis"}
TEAMS = {
    "advisor": (ADVISOR_SPECIALISTS, is_complete_advisor_verdict),
    "gold": (GOLD_SPECIALISTS, is_complete_gold_verdict),
}
MAX_PARALLEL_PAIRS = 2
MAX_TOKEN_RATIO = 6
_CONDITION = re.compile(r"\b(if|unless|below|above|breaks?|falls?|rises?|wrong)\b", re.IGNORECASE)


class _PromptCapture(MacroAdvisorService):
    """Build the real advisor prompt, then stop before any AI analysis starts."""

    prompt: Optional[Tuple[str, str]] = None

    async def _run_advisor_team(self, prompt: Tuple[str, str]) -> None:
        self.prompt = prompt


async def _capture_input(feature: str) -> Tuple[str, str]:
    if feature == "gold":
        instructions, input_text, _, _ = await XAUService()._gold_team_request()
        return instructions, input_text
    capture = _PromptCapture()
    await capture._build_advisor_payload(skip_llm=True, use_team=True)
    if capture.prompt is None:
        raise RuntimeError("The advisor prompt was not built.")
    return capture.prompt


def _english_texts(value: Any, key: str = "") -> List[str]:
    """Collect texts in one language only, so a sentence and its translation count once."""
    if isinstance(value, dict):
        return [text for k, v in value.items() if not k.endswith("_id") for text in _english_texts(v, k)]
    return [value] if isinstance(value, str) and key.endswith("_en") else []


def _scores(data: Dict[str, Any]) -> Dict[str, float]:
    rows = data.get("sub_agents") or data.get("catalysts") or {}
    return {name: float(row["hermes_score"]) for name, row in rows.items()}


def _token_total(run: Dict[str, Any]) -> int:
    children = 0
    for agent in run["agents"]:
        tokens = agent.get("tokens") or {}
        children += tokens.get("total_tokens") or tokens.get("input_tokens", 0) + tokens.get("output_tokens", 0)
    return int(run["usage"].get("total_tokens") or 0) + children


def measure(run: Dict[str, Any], input_text: str) -> Dict[str, Any]:
    texts = _english_texts(run["data"])
    return {
        "ok": run["status"] == "ok",
        "agents": run["agents_completed"],
        "foreign_numbers": len(unsupported_numbers("\n".join(texts), input_text)),
        "specific_reasons": sum(bool(re.search(r"\d", t)) and not unsupported_numbers(t, input_text) for t in texts),
        "invalidations": sum(bool(re.search(r"\d", t) and _CONDITION.search(t)) for t in texts),
        "seconds": run["duration_seconds"],
        "tokens": _token_total(run),
        "scores": _scores(run["data"]),
    }


def _drift(rows: List[Dict[str, Any]], row: Dict[str, Any]) -> Optional[float]:
    """Mean score distance from the average of all runs of the same mode, on identical input."""
    valid = [r["scores"] for r in rows if r["ok"]]
    if not row["ok"] or len(valid) < 2:
        return None
    return mean(abs(score - mean(v[name] for v in valid)) for name, score in row["scores"].items())


def _cell(value: Any) -> str:
    return "-" if value is None else f"{value:.1f}" if isinstance(value, float) else str(value)


def render_report(feature: str, state: Dict[str, Any]) -> str:
    rows = {
        mode: {int(n): measure(pair[mode], state["input"]) for n, pair in state["pairs"].items() if mode in pair}
        for mode in "AB"
    }
    lines = [
        "| Fitur | Pasangan | Mode | Agen selesai | JSON valid | Angka asing | Selisih skor | Detik | Token | Nilai Anda |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for number in sorted(rows["A"].keys() | rows["B"].keys()):
        for mode in "AB":
            row = rows[mode].get(number)
            if not row:
                continue
            valid = "ya" if row["ok"] else f"tidak ({state['pairs'][str(number)][mode]['status']})"
            agents = f"{row['agents']}/4" if mode == "B" else row["agents"]
            foreign = row["foreign_numbers"] if row["ok"] else None
            drift = _drift(list(rows[mode].values()), row)
            lines.append(
                f"| {LABELS[feature]} | {number} | {mode} | {agents} | {valid} | {_cell(foreign)} | {_cell(drift)} "
                f"| {row['seconds']} | {row['tokens'] or '?'} |  |"
            )

    a_all, b_all = list(rows["A"].values()), list(rows["B"].values())
    a_ok, b_ok = [r for r in a_all if r["ok"]], [r for r in b_all if r["ok"]]
    if not a_ok or not b_ok:
        return "\n".join(lines + ["", "Belum bisa dibandingkan: salah satu mode belum punya hasil yang valid."])

    def average(runs: List[Dict[str, Any]], key: str) -> float:
        return mean(float(r[key]) for r in runs)

    def average_drift(runs: List[Dict[str, Any]]) -> Optional[float]:
        values = [d for d in (_drift(runs, r) for r in runs) if d is not None]
        return mean(values) if values else None

    enough = sum(r["agents"] >= 3 for r in b_all)
    a_tokens, b_tokens = average(a_ok, "tokens"), average(b_ok, "tokens")
    a_drift, b_drift = average_drift(a_all), average_drift(b_all)
    checks: List[Tuple[str, Any, Any, str, Optional[bool]]] = [
        ("Run dengan minimal 3 sub-agent selesai", "-", f"{enough}/{len(b_all)}", "4 dari 5", enough >= 0.8 * len(b_all)),
        ("JSON valid", f"{len(a_ok)}/{len(a_all)}", f"{len(b_ok)}/{len(b_all)}", "B tidak lebih rendah",
         len(b_ok) / len(b_all) >= len(a_ok) / len(a_all)),
        ("Selisih skor", a_drift, b_drift, "B tidak lebih besar",
         None if a_drift is None or b_drift is None else b_drift <= a_drift),
        ("Detik (terlama)", max(r["seconds"] for r in a_all), max(r["seconds"] for r in b_all), "B di bawah 300",
         max(r["seconds"] for r in b_all) < 300),
        ("Token", a_tokens or None, b_tokens or None, f"B maksimal {MAX_TOKEN_RATIO} kali A",
         b_tokens <= MAX_TOKEN_RATIO * a_tokens if a_tokens and b_tokens else None),
    ]
    for label, key, rule, passed in (
        ("Angka asing", "foreign_numbers", "B tidak lebih banyak", lambda a, b: b <= a),
        ("Alasan dengan data spesifik", "specific_reasons", "B lebih banyak", lambda a, b: b > a),
        ("Syarat pembatalan dengan angka", "invalidations", "B tidak lebih sedikit", lambda a, b: b >= a),
    ):
        a, b = average(a_ok, key), average(b_ok, key)
        checks.append((label, a, b, rule, passed(a, b)))

    lines += ["", "| Yang diukur | A | B | Syarat B dipilih | Lulus |", "|---|---|---|---|---|"]
    lines += [
        f"| {label} | {_cell(a)} | {_cell(b)} | {rule} | {'belum terukur' if ok is None else 'ya' if ok else 'tidak'} |"
        for label, a, b, rule, ok in checks
    ]
    lines.append("| Penilaian Anda (1-5) | isi | isi | B rata-rata lebih tinggi | isi |")
    return "\n".join(lines)


def render_blind(state: Dict[str, Any]) -> str:
    """Show both answers of each pair without saying which mode wrote them."""
    parts = ["Beri nilai 1-5 untuk setiap jawaban, lalu buka kunci jawaban di file hasil (kolom blind_order)."]
    for number, pair in sorted(state["pairs"].items(), key=lambda item: int(item[0])):
        if not all(pair.get(mode, {}).get("status") == "ok" for mode in "AB"):
            continue
        for index, mode in enumerate(pair["blind_order"], start=1):
            body = json.dumps(pair[mode]["data"], ensure_ascii=False, indent=2)
            parts.append(f"## Pasangan {number}, jawaban {index}\n\n```json\n{body}\n```")
    return "\n\n".join(parts)


async def _run_pair(feature: str, number: int, state: Dict[str, Any], save: Any) -> None:
    specialists, is_valid = TEAMS[feature]
    pair = state["pairs"].setdefault(str(number), {"blind_order": random.sample("AB", 2)})
    # Alternate who goes first, so provider load does not favour one side.
    for mode in "AB" if number % 2 else "BA":
        if mode in pair:
            continue
        result = await run_team(
            feature, state["instructions"], state["input"], specialists,
            f"compare:{feature}:{state['id']}:{number}:{mode}", is_valid, delegate=mode == "B",
        )
        if result.run_id is None:
            # Nothing was measured, so keep the slot free for the next attempt.
            raise SystemExit(f"Uji berhenti, run tidak dimulai: {result.status}")
        pair[mode] = result.__dict__
        save()


async def compare(feature: str, pairs: int, output_dir: Path = OUTPUT_DIR) -> str:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{feature}.json"
    if path.exists():
        state = json.loads(path.read_text(encoding="utf-8"))
    else:
        instructions, input_text = await _capture_input(feature)
        state = {"id": int(time.time()), "instructions": instructions, "input": input_text, "pairs": {}}

    def save() -> None:
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    save()
    slots = asyncio.Semaphore(MAX_PARALLEL_PAIRS)

    async def limited(number: int) -> None:
        async with slots:
            await _run_pair(feature, number, state, save)

    await asyncio.gather(*[limited(number) for number in range(1, pairs + 1)])
    (output_dir / f"{feature}_penilaian.md").write_text(render_blind(state), encoding="utf-8")
    return render_report(feature, state)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare a single Hermes agent with a sub-agent team.")
    parser.add_argument("--feature", choices=sorted(LABELS), required=True)
    parser.add_argument("--pairs", type=int, default=1, choices=range(1, 11), metavar="1-10")
    args = parser.parse_args()
    print(asyncio.run(compare(args.feature, args.pairs)))
    print(f"\nHasil dan lembar penilaian: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
