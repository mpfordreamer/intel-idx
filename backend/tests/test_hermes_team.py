"""Hermes sub-agent team, tested against a fake Hermes server. No test uses the network."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app import scheduler
from app.agents.chat import ChatAgentService
from app.config import get_settings
from app.routers import macro
from app.schemas.arbitrage_schema import ArbitrageEvaluateRequest
from app.services import macro_advisor_service as macro_advisor
from app.services import xau_service
from app.services.fundamental_service import FundamentalAIService
from app.services.hermes import team
from app.services.hermes_service import HermesService
from app.services.macro_service import MacroService
from app.services.market_data_service import MarketDataService
from app.services.rag_knowledge_service import RAGKnowledgeService
from app.services.rl_calibration_service import RLCalibrationService
from app.services.trading_council_service import TradingCouncilService
from app.services.xau_service import XAUService
from scripts import hermes_team_compare
from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache

settings = get_settings()
GATEWAY = 'http://hermes.test'
SPECIALISTS = ['stocks', 'rates', 'gold', 'risk']
GOOD_OUTPUT = '<think>{"draft": 1}</think>```json\n{"verdict": "HOLD"}\n```'


def children(count, status='completed', **kwargs):
    """Rows of the delegate_task result, as real Hermes stores them in the session."""
    return [{'task_index': i, 'status': status, 'duration_seconds': 9, 'tokens': {'input': 40, 'output': 10}, **kwargs}
            for i in range(count)]


def completed(output=GOOD_OUTPUT):
    return {'status': 'completed', 'output': output, 'usage': {'total_tokens': 900}, 'runtime': {'model': 'test-model'}}


class FakeHermes:
    def __init__(self, rows, enabled=('todo', 'delegation'), run_status=202):
        self.agents = [row for row in rows if 'task_index' in row]
        # Without a final row the run never ends.
        self.final = next((row for row in rows if 'task_index' not in row), {'status': 'running'})
        self.enabled, self.run_status, self.polls = enabled, run_status, 0
        self.delegation = {'results': self.agents}
        self.calls, self.run_requests = [], []

    def __call__(self, request):
        self.calls.append((request.method, request.url.path))
        path = request.url.path
        if path == '/v1/toolsets':
            names = {'todo', 'delegation', 'terminal', 'web'} | set(self.enabled)
            return httpx.Response(200, json={'data': [
                {'name': n, 'enabled': n in self.enabled, 'tools': []} for n in names]})
        if path == '/v1/runs':
            self.run_requests.append(request)
            return httpx.Response(self.run_status, json={'run_id': 'run_1', 'status': 'started'})
        if path == '/api/sessions/run_1/messages':
            return httpx.Response(200, json={'data': [
                {'role': 'user', 'content': 'price 100'},
                *([{'role': 'tool', 'tool_name': 'delegate_task', 'content': json.dumps(self.delegation)}]
                  if self.agents else []),
                {'role': 'assistant', 'content': GOOD_OUTPUT}]})
        if path.endswith('/stop'):
            return httpx.Response(200, json={})
        self.polls += 1
        if self.polls == 1:
            raise httpx.ReadTimeout('slow gateway')
        return httpx.Response(200, json={'status': 'running'} if self.polls == 2 else self.final)

    @property
    def stopped(self):
        return ('POST', '/v1/runs/run_1/stop') in self.calls


@pytest.fixture
def hermes(monkeypatch):
    monkeypatch.setattr(settings, 'HERMES_API_KEY', 'test-key')
    monkeypatch.setattr(team, 'resolve_hermes_endpoints', lambda _s: ([], [GATEWAY]))
    monkeypatch.setattr(team, 'POLL_SECONDS', 0.01)

    def install(rows, **kwargs):
        server = FakeHermes(rows, **kwargs)
        client = httpx.AsyncClient(transport=httpx.MockTransport(server))
        monkeypatch.setattr(team, 'get_http_client', lambda: client)
        return server
    return install


@pytest.fixture
def shared_cache(monkeypatch):
    """The Redis and SQLite cache that worker and web both read."""
    store = {}

    async def get_cached(key):
        return json.loads(store[key]) if key in store else None

    async def set_cached(key, data, ttl_seconds=0):
        store[key] = json.dumps(data)
    monkeypatch.setattr(YahooRateLimiterAndCache, 'get_cached', get_cached)
    monkeypatch.setattr(YahooRateLimiterAndCache, 'set_cached', set_cached)
    return store


def run(delegate=True, is_valid=lambda data: 'verdict' in data):
    return asyncio.run(team.run_team('advisor', 'Return JSON.', 'price 100', SPECIALISTS, 'key-1',
                                     is_valid, delegate=delegate))


def test_team_result_counts_only_finished_agents(hermes):
    server = hermes([*children(3), *children(1, status='timeout'), completed()])
    result = run()
    assert result.ok and result.data == {'verdict': 'HOLD'}
    assert (result.agents_completed, result.agents_total) == (3, 4)
    assert result.usage['total_tokens'] == 900 and result.model == 'test-model'
    request = server.run_requests[0]
    body = json.loads(request.content)
    assert request.headers['Idempotency-Key'] == 'key-1' and 'session_id' not in body
    assert all(name in body['instructions'] for name in SPECIALISTS)
    # Real Hermes runs sub-agents in the background, too late for the answer, unless a history is sent.
    assert [turn['role'] for turn in body['conversation_history']] == ['user', 'assistant']
    assert result.agents[0] == {'status': 'completed', 'duration': 9,
                                'tokens': {'input_tokens': 40, 'output_tokens': 10}}
    assert server.polls == 3 and not server.stopped


def test_agents_sent_to_the_background_do_not_count(hermes):
    server = hermes([*children(4), completed()])
    server.delegation = {'status': 'dispatched', 'mode': 'background', 'count': 4}
    assert run().status == 'only_0_agents_completed'


@pytest.mark.parametrize('events, status', [
    ([completed('{"verdict": "I asked four sub-agents"}')], 'only_0_agents_completed'),
    ([*children(2), *children(2, status='timeout'), completed()], 'only_2_agents_completed'),
    ([*children(4), completed('not json')], 'invalid_json'),
    ([*children(4), completed('{"other": 1}')], 'invalid_json'),
])
def test_unusable_answers_are_rejected(hermes, events, status):
    hermes(events)
    assert run().status == status


@pytest.mark.parametrize('status', ['failed', 'cancelled', 'interrupted'])
def test_broken_runs_are_stopped(hermes, status):
    server = hermes([*children(4), {'status': status}])
    assert run().status == f'run_{status}' and server.stopped


def test_timeout_stops_the_run(hermes, monkeypatch):
    monkeypatch.setattr(team, 'TEAM_TIMEOUT_SECONDS', 0.2)
    server = hermes(children(1))
    assert run().status == 'timeout' and server.stopped


@pytest.mark.parametrize('enabled, status', [
    (('delegation', 'terminal'), 'unsafe_tools_enabled: terminal'),
    (('todo',), 'delegation_disabled'),
])
def test_wrong_tools_block_the_run_before_it_starts(hermes, enabled, status):
    server = hermes([*children(4), completed()], enabled=enabled)
    assert run().status == status and not server.run_requests


def test_key_conflict_and_missing_key_do_not_raise(hermes, monkeypatch):
    hermes([], run_status=409)
    assert run().status == 'run_http_409'
    monkeypatch.setattr(settings, 'HERMES_API_KEY', None)
    monkeypatch.setattr(settings, 'HERMES_API_SERVER_KEY', None)
    server = hermes([])
    assert run().status == 'api_key_missing' and not server.calls


def test_single_mode_must_not_delegate(hermes):
    server = hermes([completed()])
    result = run(delegate=False)
    assert result.ok and result.agents_total == 0
    assert 'do not call delegate_task' in json.loads(server.run_requests[0].content)['instructions']
    hermes([*children(1), completed()])
    assert run(delegate=False).status == 'single_run_delegated'


def test_worker_result_reaches_the_web_process_and_obeys_the_switch(shared_cache, monkeypatch):
    saved = team.TeamResult(status='ok', data={'verdict': 'HOLD'}, agents_completed=4, agents_total=4)
    asyncio.run(team.save_team_result('advisor', saved))
    monkeypatch.setattr(settings, 'HERMES_TEAM_ENABLED', True)
    assert asyncio.run(team.load_team_result('advisor')) == saved
    monkeypatch.setattr(settings, 'HERMES_TEAM_ENABLED', False)
    assert asyncio.run(team.load_team_result('advisor')) is None
    monkeypatch.setattr(settings, 'HERMES_TEAM_ENABLED', True)
    asyncio.run(team.clear_team_result('advisor'))
    assert asyncio.run(team.load_team_result('advisor')) is None


def test_other_provider_keys_are_never_sent_to_hermes(monkeypatch):
    monkeypatch.setattr(settings, 'HERMES_API_KEY', None)
    monkeypatch.setattr(settings, 'HERMES_API_SERVER_KEY', None)
    monkeypatch.setattr(settings, 'BIFROST_API_KEY', 'bifrost-secret')
    service = HermesService()
    service.chat_endpoints = [f'{GATEWAY}/v1/chat/completions']
    seen = {}

    async def fake_gateway(**kwargs):
        seen.update(kwargs)
        return 'ok'
    monkeypatch.setattr('app.services.hermes_service.invoke_hermes_gateway', fake_gateway)
    asyncio.run(service.invoke_agent([{'role': 'user', 'content': 'hi'}]))
    assert seen['api_key'] == '' and seen['chat_endpoints'] == []


ASSETS = ('IDX_EQUITIES', 'US_EQUITIES', 'GOLD_SILVER', 'BTC_CRYPTO', 'CASH_USD', 'CASH_IDR')
BARS = [{'time': 1700000000 + i * 86400, 'open': 100 + i, 'high': 102 + i, 'low': 99 + i,
         'close': 101 + i, 'volume': 5} for i in range(80)]


def advisor_verdict(score=77):
    return {
        'primary_focus_decision': {'priority_1_group_decision': {'chosen_group': 'ASSETS'}},
        'sub_agents': {name: {'hermes_score': score, 'outlook_id': 'dari tim'} for name in ASSETS},
    }


def gold_verdict():
    return {
        'summary_id': 'Emas ditopang yield turun — kuat.', 'summary_en': 'Falling yields support gold.',
        'invalidation_id': 'Batal jika yield naik.', 'invalidation_en': 'Wrong if yields rise.',
        'catalysts': {name: {'hermes_score': 60, 'note_id': f'catatan {name}', 'note_en': f'note {name}'}
                      for name in xau_service.GOLD_TEAM_CATALYSTS},
    }


def team_ok(data):
    return team.TeamResult(status='ok', data=data, agents_completed=4, agents_total=4, created_at='2026-12-28T06:35:00')


@pytest.fixture
def tickets(monkeypatch):
    """Every evaluation ticket that would be written to the database."""
    record = AsyncMock(return_value=1)
    monkeypatch.setattr(RLCalibrationService, 'record_prediction_tickets', record)
    monkeypatch.setattr(RLCalibrationService, 'get_calibration_context', AsyncMock(return_value={}))
    monkeypatch.setattr(RAGKnowledgeService, 'query_sector_recap_context', AsyncMock(return_value=[]))
    return record


@pytest.fixture
def advisor(monkeypatch, shared_cache, tickets):
    monkeypatch.setattr(settings, 'HERMES_TEAM_ENABLED', True)
    for cls, name, value in (
        (HermesService, 'get_indonesian_macro_subagent', {'composite_macro_score': 61, 'stance_badge': 'BULLISH'}),
        (HermesService, 'get_us_macro_subagent', {'composite_macro_score': 58, 'stance_badge': 'NEUTRAL'}),
        (XAUService, 'get_gold_intelligence', {}),
        (MacroService, 'get_commodities_charts', {}),
        (MacroService, 'get_bonds_live_telemetry', {}),
        (MacroService, 'get_fx_cash_live_telemetry', {}),
        (TradingCouncilService, 'get_upcoming_high_impact_events', []),
        (MarketDataService, 'get_daily_candles_for_indicators', BARS),
        (FundamentalAIService, 'get_btc_fundamental', None),
        (macro_advisor.MacroAdvisorService, '_load_cached_advisor', None),
        (macro_advisor.MacroAdvisorService, '_persist_payload', None),
        (macro_advisor.MacroAdvisorService, '_gather_categorized_news_buckets',
         {cat: [] for cat in macro_advisor._VALID_NEWS_CATS}),
        (macro_advisor.MacroAdvisorService, '_invoke_hermes_news_classifier', None),
    ):
        monkeypatch.setattr(cls, name, AsyncMock(return_value=value))
    single = AsyncMock(return_value=advisor_verdict(55))
    start_team = AsyncMock(return_value=team_ok(advisor_verdict()))
    monkeypatch.setattr(macro_advisor.MacroAdvisorService, '_invoke_hermes_expert_decision', single)
    monkeypatch.setattr(macro_advisor, 'run_team', start_team)
    return SimpleNamespace(service=macro_advisor.MacroAdvisorService(), single=single, start_team=start_team)


def scores(payload):
    return {report.hermes_ai_score for report in payload.sub_agent_reports}


def test_scheduled_advisor_uses_the_team_and_web_builds_reuse_it(advisor, tickets):
    payload = asyncio.run(advisor.service._build_advisor_payload(use_team=True))
    assert scores(payload) == {77} and payload.agent_team['agents_completed'] == 4
    assert tickets.await_count == 6 and not advisor.single.await_count

    for skip_llm in (True, False):
        again = asyncio.run(advisor.service._build_advisor_payload(skip_llm=skip_llm))
        assert scores(again) == {77} and again.agent_team == payload.agent_team
    assert advisor.start_team.await_count == 1 and tickets.await_count == 6
    assert not advisor.single.await_count


def test_failed_team_falls_back_to_the_single_call(advisor, tickets, shared_cache):
    asyncio.run(team.save_team_result('advisor', team_ok(advisor_verdict(90))))
    advisor.start_team.return_value = team.TeamResult(status='timeout')
    payload = asyncio.run(advisor.service._build_advisor_payload(use_team=True))
    assert scores(payload) == {55} and payload.agent_team is None
    assert tickets.await_count == 6
    assert asyncio.run(team.load_team_result('advisor')) is None


def test_switched_off_team_never_starts(advisor, monkeypatch):
    monkeypatch.setattr(settings, 'HERMES_TEAM_ENABLED', False)
    payload = asyncio.run(advisor.service._build_advisor_payload(use_team=True))
    assert scores(payload) == {55} and not advisor.start_team.await_count


def test_public_force_refresh_never_starts_the_team(advisor, monkeypatch):
    background = MagicMock()
    monkeypatch.setattr(macro_advisor.MacroAdvisorService, '_trigger_background_refresh', background)
    monkeypatch.setattr(macro_advisor, '_ADVISOR_BUILD_LOCK', None)
    asyncio.run(macro.get_multi_asset_macro_advisor(force_refresh=True))
    assert not advisor.start_team.await_count
    assert all('use_team' not in call.kwargs for call in background.call_args_list)


def test_only_the_scheduled_job_asks_for_the_team(monkeypatch):
    refresh = AsyncMock(side_effect=RuntimeError('stop here'))
    monkeypatch.setattr(macro_advisor.MacroAdvisorService, 'get_advisor_recommendation', refresh)
    asyncio.run(scheduler.scheduled_daily_macro_advisor_refresh())
    assert refresh.await_args.kwargs['use_team'] is True


@pytest.mark.parametrize('damage', [
    lambda v: v['sub_agents'].pop('CASH_IDR'),
    lambda v: v['sub_agents']['BTC_CRYPTO'].update(hermes_score=None),
    lambda v: v.pop('primary_focus_decision'),
])
def test_incomplete_advisor_verdict_is_invalid(damage):
    verdict = advisor_verdict()
    assert macro_advisor.is_complete_advisor_verdict(verdict)
    damage(verdict)
    assert not macro_advisor.is_complete_advisor_verdict(verdict)


@pytest.fixture
def gold(monkeypatch, shared_cache, tickets):
    monkeypatch.setattr(settings, 'HERMES_TEAM_ENABLED', True)
    for cls, name, value in (
        (XAUService, 'get_gold_intelligence', {'price_usd': 4000.0, 'macro_drivers': {'dxy_dollar_index': 98.0}}),
        (XAUService, 'get_arbitrage_news', [{'title': 'Fed holds rates'}]),
        (TradingCouncilService, 'fetch_live_economic_calendar', []),
        (MarketDataService, 'get_daily_candles_for_indicators', BARS),
    ):
        monkeypatch.setattr(cls, name, AsyncMock(return_value=value))
    monkeypatch.setattr(XAUService, '_get_live_or_cached_xau_spot', lambda self: 4000.0)
    single = AsyncMock(return_value='{"hermes_score": 40}')
    monkeypatch.setattr(HermesService, 'invoke_agent', single)
    start_team = AsyncMock(return_value=team_ok(gold_verdict()))
    monkeypatch.setattr(xau_service, 'run_team', start_team)
    return SimpleNamespace(service=XAUService(), single=single, start_team=start_team)


def cpi_request(service, **kwargs):
    template = next(t for t in service.get_arbitrage_catalyst_templates() if t.catalyst_id == 'CPI')
    return ArbitrageEvaluateRequest(catalyst_id='CPI', metrics=template.metrics, **kwargs)


def test_gold_team_result_is_shown_without_a_new_ai_call(gold, tickets):
    assert asyncio.run(gold.service.refresh_gold_team()) is True
    assert tickets.await_count == 4
    res = asyncio.run(gold.service.evaluate_arbitrage_4_news_async(cpi_request(gold.service)))
    assert res.agent_team['note'] == 'catatan CPI' and '—' not in res.agent_team['summary']
    english = asyncio.run(gold.service.evaluate_arbitrage_4_news_async(cpi_request(gold.service, lang='en')))
    assert english.agent_team['summary'] == 'Falling yields support gold.'
    assert not gold.single.await_count and tickets.await_count == 4


def test_gold_team_gets_the_released_figures_and_headlines(gold):
    asyncio.run(gold.service.refresh_gold_team())
    data = json.loads(gold.start_team.await_args.args[2])
    assert [r['release'] for r in data['releases']] == ['PPI', 'CPI', 'NFP', 'FOMC']
    assert data['headlines'] == ['Fed holds rates'] and data['spot_usd'] == 4000.0


def test_gold_team_never_gets_sample_figures(gold, monkeypatch):
    released = {'country': 'US', 'date': '2026-12-15', 'title': 'PPI MoM', 'actual': '0.4%',
                'forecast': 'Konsensus 0.2%', 'previous': 'Sebelumnya 0.1%'}
    monkeypatch.setattr(TradingCouncilService, 'fetch_live_economic_calendar', AsyncMock(return_value=[released]))
    asyncio.run(gold.service.refresh_gold_team())
    instructions, input_text = gold.start_team.await_args.args[1:3]
    releases = {r['release']: r for r in json.loads(input_text)['releases']}
    assert [f['actual'] for f in releases['PPI']['figures']] == ['0.4%']
    assert releases['NFP']['figures'] == [] and releases['NFP']['regime'] is None
    assert releases['PPI']['regime'] is None
    assert 'never zero' in instructions


def test_changed_cpi_figure_drops_only_the_cpi_view(gold):
    asyncio.run(gold.service.refresh_gold_team())
    changed = cpi_request(gold.service)
    changed.metrics[0].actual = '9.9%'
    res = asyncio.run(gold.service.evaluate_arbitrage_4_news_async(changed))
    assert res.agent_team is None and gold.single.await_count == 1
    ppi = asyncio.run(gold.service.evaluate_arbitrage_4_news_async(ArbitrageEvaluateRequest(catalyst_id='PPI')))
    assert ppi.agent_team is not None


def test_simulation_and_failed_team_use_the_old_path(gold, tickets):
    asyncio.run(gold.service.refresh_gold_team())
    simulated = asyncio.run(gold.service.evaluate_arbitrage_4_news_async(cpi_request(gold.service, is_simulation=True)))
    assert simulated.agent_team is None and tickets.await_count == 4
    gold.start_team.return_value = team.TeamResult(status='run_failed')
    assert asyncio.run(gold.service.refresh_gold_team()) is False
    res = asyncio.run(gold.service.evaluate_arbitrage_4_news_async(cpi_request(gold.service)))
    assert res.agent_team is None and gold.single.await_count == 1 and tickets.await_count == 5


def test_incomplete_gold_verdict_is_invalid():
    verdict = gold_verdict()
    assert xau_service.is_complete_gold_verdict(verdict)
    verdict['catalysts'].pop('FOMC')
    assert not xau_service.is_complete_gold_verdict(verdict)


def test_chat_context_shows_real_macro_scores(monkeypatch):
    for cls, name, value in (
        (macro_advisor.MacroAdvisorService, 'get_advisor_recommendation', None),
        (HermesService, 'get_indonesian_macro_subagent',
         {'composite_macro_score': 61, 'stance_badge': 'BULLISH', 'ihsg_direction': 'NAIK', 'leading_sectors': ['Energi']}),
        (HermesService, 'get_us_macro_subagent', {'composite_macro_score': 58, 'wall_street_direction': 'TURUN'}),
        (FundamentalAIService, 'get_global_macro_fundamental', None),
        (RAGKnowledgeService, 'query_sector_recap_context', []),
    ):
        monkeypatch.setattr(cls, name, AsyncMock(return_value=value))
    blocks, _ = asyncio.run(ChatAgentService._build_unified_market_context('ihsg', None, None))
    text = '\n'.join(blocks)
    assert 'Skor 61/100 (BULLISH) | Arah: NAIK | Sektor Unggulan: Energi' in text
    assert 'Skor 58/100' in text and 'Arah: TURUN' in text


def test_compare_captures_the_advisor_prompt_without_ai_or_tickets(advisor, tickets):
    instructions, input_text = asyncio.run(hermes_team_compare._capture_input('advisor'))
    assert 'primary_focus_decision' in instructions and 'SubAgents:' in input_text
    assert not advisor.single.await_count and not advisor.start_team.await_count and not tickets.await_count


def test_compare_prints_both_modes_and_does_not_repeat_pairs(gold, tickets, tmp_path, monkeypatch, shared_cache):
    order = []

    async def fake_run(feature, instructions, input_text, specialists, key, is_valid, delegate=True):
        order.append(key.rsplit(':', 2)[1:])
        data = gold_verdict()
        data['summary_en'] = 'Spot is 4000.0.' if delegate else 'Spot is 9999.'
        return team.TeamResult(
            status='ok', run_id='run_1', data=data, agents_completed=4 if delegate else 0, duration_seconds=12.0,
            agents=[{'status': 'completed', 'tokens': {'input_tokens': 50, 'output_tokens': 50}}] * (4 if delegate else 0),
            usage={'total_tokens': 100})
    monkeypatch.setattr(hermes_team_compare, 'run_team', fake_run)
    asyncio.run(hermes_team_compare.compare('gold', 1, tmp_path))
    report = asyncio.run(hermes_team_compare.compare('gold', 2, tmp_path))
    assert order == [['1', 'A'], ['1', 'B'], ['2', 'B'], ['2', 'A']]
    assert '| Gold Analysis | 1 | A | 0 | ya | 1 | 0.0 | 12.0 | 100 |  |' in report
    assert '| Gold Analysis | 1 | B | 4/4 | ya | 0 | 0.0 | 12.0 | 500 |  |' in report
    assert '| Alasan dengan data spesifik | 0.0 | 1.0 | B lebih banyak | ya |' in report
    blind = (tmp_path / 'gold_penilaian.md').read_text(encoding='utf-8')
    assert blind.count('jawaban 1') == 2 and 'mode' not in blind.lower()
    assert not tickets.await_count and not shared_cache


def test_compare_reports_a_failed_mode(gold, tmp_path, monkeypatch):
    monkeypatch.setattr(hermes_team_compare, 'run_team', AsyncMock(
        return_value=team.TeamResult(status='timeout', run_id='run_1')))
    report = asyncio.run(hermes_team_compare.compare('gold', 1, tmp_path))
    assert 'tidak (timeout)' in report and 'Belum bisa dibandingkan' in report


def test_compare_can_be_repeated_when_no_run_started(gold, tmp_path, monkeypatch):
    monkeypatch.setattr(hermes_team_compare, 'run_team', AsyncMock(
        return_value=team.TeamResult(status='unsafe_tools_enabled: terminal')))
    with pytest.raises(SystemExit, match='terminal'):
        asyncio.run(hermes_team_compare.compare('gold', 1, tmp_path))
    assert 'A' not in json.loads((tmp_path / 'gold.json').read_text(encoding='utf-8'))['pairs'].get('1', {})
