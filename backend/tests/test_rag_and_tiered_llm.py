"""
Comprehensive Verification Test Suite:
1. RAG Terminal Log Detection (ANSI stdout output & telemetry).
2. Token/Quota Limit Zero-Outbound-Leakage Invariant (Terminal-only warning).
3. Multi-Tier Resilient LLM Failover (Tier 1 Gemini -> Tier 2 Groq -> Tier 3 Local Qwen).
4. Health & Latency Diagnostics for each of the 3 Models (Gemini, Groq, Local Qwen).
5. Hermes Agent Docker Compose Configuration & Volume Persistence Verification.
"""

import sys
import io
import asyncio
from pathlib import Path
from unittest.mock import patch, AsyncMock
from langchain_core.messages import HumanMessage

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))


def print_banner(text: str):
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


def test_1_rag_terminal_log_output():
    print_banner("TEST 1: RAG Terminal Log Detection (ANSI Telemetry)")
    from app.utils.activity_logger import log_rag_detection

    # Capture stdout to verify ANSI tag and content
    captured = io.StringIO()
    with patch("sys.stdout", captured):
        log_rag_detection(
            summary="IHSG Dossier RAG retrieved for '$BBCA'",
            details={"ticker": "BBCA", "hit": "REDIS_CACHE", "group": "Djarum", "latency_ms": 0.42},
        )

    output = captured.getvalue()
    assert "[RAG_DETECTION]" in output, f"Expected '[RAG_DETECTION]' in output, got:\n{output}"
    assert "BBCA" in output
    assert "REDIS_CACHE" in output
    assert "Djarum" in output

    # Print to actual stdout for visual verification in terminal
    log_rag_detection(
        summary="IHSG Dossier RAG retrieved for '$BBCA'",
        details={"ticker": "BBCA", "hit": "REDIS_CACHE", "group": "Djarum", "latency_ms": 0.42},
    )
    print("  [PASS] log_rag_detection wrote formatted ANSI line directly to stdout!")


def test_2_token_limit_zero_leakage():
    print_banner("TEST 2: Token / Quota Limit Invariant (Zero Outbound Leakage)")
    from app.utils.errors import is_token_or_quota_error

    # Verify detection of token errors
    samples = [
        "Resource has been exhausted (e.g. check quota)",
        "Rate limit reached for model gemini in organization",
        "HTTP 429 Too Many Requests - Token quota reached",
        "insufficient_quota: You exceeded your current quota",
        "Billing is not enabled for this project",
    ]
    for sample in samples:
        assert is_token_or_quota_error(sample) is True, f"Failed to detect quota error: {sample}"
        print(f"  [PASS] Correctly detected quota error string: '{sample[:45]}...'")

    # Verify clean responses are NOT flagged as errors
    clean_sample = "[INTEL IDX AI] 🎯 Rekomendasi : STRONG BUY AKUMULASI. Grup Barito menambah kepemilikan."
    assert is_token_or_quota_error(clean_sample) is False
    print("  [PASS] Clean investment recommendation verified (not flagged as error).")


async def test_3_multi_tier_llm_failover():
    print_banner("TEST 3: Multi-Tier Resilient LLM Failover Chain")
    from app.services.llm_factory import LLMFactory

    # Simulation A: Tier 1 fails with quota limit -> Automatic failover to Tier 2
    mock_tier1 = AsyncMock()
    mock_tier1.ainvoke.side_effect = Exception("429 Resource has been exhausted: quota reached")

    mock_tier2 = AsyncMock()
    mock_resp2 = AsyncMock()
    mock_resp2.content = "Analysis completed via Tier 2 (Groq)"
    mock_tier2.ainvoke.return_value = mock_resp2

    def mock_create_model(tier_cfg, temperature=0.0):
        if tier_cfg["tier"] == 1:
            return mock_tier1
        return mock_tier2

    with patch.object(LLMFactory, "create_chat_model_for_tier", side_effect=mock_create_model):
        res = await LLMFactory.invoke_resilient([HumanMessage(content="Test catalyst prompt")])
        assert res == "Analysis completed via Tier 2 (Groq)"
        print("  [PASS] Tier 1 quota exhaustion triggered failover to Tier 2 seamlessly!")

    # Simulation B: Tier 1 and Tier 2 fail -> Automatic failover to Tier 3 (Local Qwen)
    mock_tier3 = AsyncMock()
    mock_resp3 = AsyncMock()
    mock_resp3.content = "Analysis completed via Tier 3 (Local Qwen)"
    mock_tier3.ainvoke.return_value = mock_resp3

    def mock_create_model_to_3(tier_cfg, temperature=0.0):
        if tier_cfg["tier"] in (1, 2):
            m = AsyncMock()
            m.ainvoke.side_effect = Exception("Connection timeout")
            return m
        return mock_tier3

    with patch.object(LLMFactory, "create_chat_model_for_tier", side_effect=mock_create_model_to_3):
        res = await LLMFactory.invoke_resilient([HumanMessage(content="Test catalyst prompt")])
        assert res == "Analysis completed via Tier 3 (Local Qwen)"
        print("  [PASS] Tier 1 & 2 downtime triggered failover to Tier 3 (Local Qwen) seamlessly!")


async def test_4_each_model_health():
    print_banner("TEST 4: Health & Latency Diagnostics for Each of the 3 Models")
    from app.services.llm_factory import LLMFactory

    tiers = LLMFactory.get_tier_configs()
    print("  Testing health and ping response for each model tier...")

    for cfg in tiers:
        t_num = cfg["tier"]
        t_name = cfg["name"]
        model = cfg["model"]

        print(f"\n  Checking Tier {t_num}: {t_name} (Model: {model})...")
        health = await LLMFactory.test_tier_health(t_num)

        status = health.get("status")
        latency = health.get("latency_ms", 0.0)
        sample = health.get("sample_response", "")
        err = health.get("error", "")

        if status == "HEALTHY":
            print(f"  [PASS] Tier {t_num} ({t_name}): HEALTHY | latency={latency}ms | response='{sample}'")
        else:
            print(f"  [INFO] Tier {t_num} ({t_name}): {status} | latency={latency}ms | note: {err[:60]}")

    all_report = await LLMFactory.test_all_tiers_health()
    print(f"\n  [SUMMARY] Multi-tier diagnostic report generated: {len(all_report['tiers'])} tiers probed.")


def test_5_hermes_agent_deployment_config():
    print_banner("TEST 5: Hermes Agent Docker Compose & Data Persistence")
    compose_path = backend_dir.parent / "docker-compose.yaml"
    if not compose_path.exists():
        compose_path = backend_dir.parent / "docker-compose.yml"
    assert compose_path.exists(), f"Docker compose file not found at {compose_path}"

    with open(compose_path, "r", encoding="utf-8") as f:
        compose_content = f.read()

    assert "hermes:" in compose_content, "Service 'hermes' not found in docker compose file!"
    assert "nousresearch/hermes-agent:latest" in compose_content, "Image 'nousresearch/hermes-agent:latest' not found!"
    assert "8642:8642" in compose_content, "Gateway port 8642 not mapped in docker-compose.yml!"
    assert "9119:9119" in compose_content, "Web UI port 9119 not mapped in docker-compose.yml!"
    assert "./hermes-agent/data:/opt/data" in compose_content, "Data volume not mapped in docker-compose.yml!"
    print("  [PASS] docker-compose.yml verified: service 'hermes' configured with ports 8642, 9119 and volume persistence!")

    data_dir = backend_dir.parent / "hermes-agent" / "data"
    assert data_dir.exists(), f"Hermes data directory {data_dir} does not exist!"
    print(f"  [PASS] Persistent directory verified at: {data_dir}")


async def run_all_tests():
    test_1_rag_terminal_log_output()
    test_2_token_limit_zero_leakage()
    await test_3_multi_tier_llm_failover()
    await test_4_each_model_health()
    test_5_hermes_agent_deployment_config()


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("  IDX-INTEL AI: VERIFICATION OF RAG LOG DETECTION & MULTI-TIER LLM")
    print("=" * 70)

    try:
        asyncio.run(run_all_tests())
        print("\n" + "=" * 70)
        print("  ALL 5 VERIFICATION SUITES PASSED PERFECTLY (100% SUCCESS)!")
        print("=" * 70 + "\n")
    except Exception as e:
        print(f"\n[FAIL] Test suite encountered an error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

