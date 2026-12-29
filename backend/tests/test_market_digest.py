"""One short digest per group per weekday, with every outbound call replaced by a fake."""

from datetime import datetime, timedelta, timezone
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import scheduler
from app.routers import idx, sectors, us
from app.schemas.event_schema import ScrapedRawDocument
from app.services import broadcast_service, market_digest_service as digest
from app.services import sector_service
from app.services.sector_mapping import resolve_alert_market

# The nodes package exports functions under the same names as these modules.
notify = import_module('app.agents.nodes.notification_node')
formatter = import_module('app.agents.nodes.wa_formatter_node')

WIB = timezone(timedelta(hours=7))
MONDAY = datetime(2026, 12, 28, 8, 15, tzinfo=WIB)
IDX_GROUP, US_GROUP = 'idx-group@g.us', 'us-group@g.us'


def event(ticker, score, stance='BUY', title=None, text='', event_type='SMART_MONEY_MOVE'):
    return SimpleNamespace(ticker=ticker, title=title or f'{ticker} umumkan aksi korporasi',
                           raw_text=text, recommendation_class=stance, event_type=event_type,
                           extracted_json={'rating_score': score, 'market': 'idx'})


def doc(ticker='BBCA', title='BBCA umumkan pembelian kembali saham', source='CNBC_RSS'):
    return ScrapedRawDocument(ticker=ticker, title=title, raw_text=title, source_name=source,
                              source_url='https://example.test/a',
                              publication_date=datetime.now(timezone.utc))


class FakeRedis:
    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ex=None, nx=False):
        if nx and key in self.data:
            return None
        self.data[key] = value
        return True

    async def delete(self, key):
        self.data.pop(key, None)

    async def incr(self, key):
        self.data[key] = int(self.data.get(key, 0)) + 1
        return self.data[key]

    async def expire(self, key, ttl):
        return True


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def commit(self):
        return None


@pytest.fixture
def events(monkeypatch):
    rows = []
    monkeypatch.setattr(digest, 'async_session_factory', FakeSession)
    monkeypatch.setattr(digest, 'EventRepository',
                        lambda session: SimpleNamespace(get_events_since=AsyncMock(return_value=rows)))
    return rows


def answer(monkeypatch, value):
    call = AsyncMock(side_effect=value if isinstance(value, Exception) else None, return_value=value)
    monkeypatch.setattr(digest.LLMFactory, 'invoke_for_broadcast', call)
    return call


async def test_twenty_buy_events_become_one_message_with_three_items(events, monkeypatch):
    events.extend(event(f'AA{chr(65 + i)}{chr(65 + i)}', 60 + i) for i in range(20))
    answer(monkeypatch, '{"market": "Pasar cenderung positif.", "reasons": {}}')
    text = await digest.build_market_digest('idx', MONDAY)
    assert text.startswith('IDX INTEL AI | Sen, 28 Des')
    assert [line for line in text.splitlines() if line[:2] in ('1.', '2.', '3.', '4.')] == [
        '1. AATT - BUY', '2. AASS - BUY', '3. AARR - BUY']
    assert 'Pasar: Pasar cenderung positif.' in text


async def test_one_item_per_ticker_and_strong_warnings_rank_with_strong_buys(events, monkeypatch):
    events.extend([event('BBCA', 70), event('BBCA', 90, 'STRONG_BUY_AKUMULASI'),
                   event('GOTO', 12, 'AVOID'), event('TLKM', 63, 'ACCUMULATE_ON_WEAKNESS')])
    answer(monkeypatch, RuntimeError('quota'))
    text = await digest.build_market_digest('idx', MONDAY)
    assert '1. BBCA - BUY' in text and '2. GOTO - AVOID' in text and '3. TLKM - BUY' in text
    assert text.count('BBCA - ') == 1


async def test_neutral_irrelevant_and_unrated_news_send_nothing(events, monkeypatch):
    call = answer(monkeypatch, '{}')
    events.extend([event('BBRI', 52, 'HOLD_WATCH'), event('BMRI', 95, event_type='IRRELEVANT'),
                   event('ASII', None), event('GLOBAL_MACRO', 95)])
    assert await digest.build_market_digest('idx', MONDAY) is None
    call.assert_not_awaited()


async def test_ai_cannot_add_tickers_change_stance_or_invent_numbers(events, monkeypatch):
    events.extend([event('BBCA', 80, title='BBCA beli kembali saham Rp 5 triliun'),
                   event('TLKM', 75, title='TLKM lepas menara')])
    answer(monkeypatch, '{"market": "IHSG naik 9%.", "reasons": {"BBCA": "Buyback Rp 5 triliun.", '
                        '"TLKM": "Laba naik 77%.", "FAKE": "Beli sekarang."}}')
    text = await digest.build_market_digest('idx', MONDAY)
    assert 'Buyback Rp 5 triliun.' in text and 'TLKM lepas menara' in text
    assert 'FAKE' not in text and '77' not in text and '9%' not in text


async def test_message_stays_short_and_plain_when_ai_rambles(events, monkeypatch):
    events.extend(event(t, 80, title='Judul panjang ' * 30) for t in ('BBCA', 'TLKM', 'ASII'))
    long = 'kata https://spam.test ' * 60
    answer(monkeypatch, digest.json.dumps({'market': long, 'reasons': {'BBCA': long, 'TLKM': '*tebal*\n\nbaris'}}))
    text = await digest.build_market_digest('idx', MONDAY)
    assert len(text) <= 700 and 'http' not in text and '*' not in text
    assert text.endswith('Ternak Automation. Bukan ajakan transaksi, DYOR.')
    assert broadcast_service.BroadcastService.append_branding_footer(text) == text


@pytest.mark.parametrize('now,hours', [(MONDAY, 72), (MONDAY + timedelta(days=1), 24)])
async def test_monday_covers_the_weekend(monkeypatch, now, hours):
    seen = AsyncMock(return_value=[])
    monkeypatch.setattr(digest, 'async_session_factory', FakeSession)
    monkeypatch.setattr(digest, 'EventRepository', lambda session: SimpleNamespace(get_events_since=seen))
    await digest.build_market_digest('us', now)
    assert seen.await_args.args == (now - timedelta(hours=hours), 'us')


@pytest.mark.parametrize('source,ticker,title,expected', [
    ('CNBC_RSS', 'BBCA', 'BBCA buyback saham', 'idx'),
    ('YAHOO_FINANCE', 'AAPL', 'Apple raises guidance', 'us'),
    ('YAHOO_FINANCE', 'AAPL', 'European Commission fines Apple', None),
])
def test_market_is_resolved_once_for_both_nodes(source, ticker, title, expected):
    assert resolve_alert_market(source, ticker, title) == expected


@pytest.fixture
def pipeline(monkeypatch):
    redis, posts, fanout = FakeRedis(), [], AsyncMock()
    subscribers = []

    async def post(url, json=None, **kwargs):
        posts.append(json['chatId'])
        return SimpleNamespace(status_code=200, text='ok')

    monkeypatch.setattr(notify, 'settings', SimpleNamespace(
        BROADCAST_CHAT_ID=IDX_GROUP, BROADCAST_CHAT_ID_SP500=US_GROUP,
        WAHA_SESSION='test', WAHA_API_KEY=None, WAHA_API_URL='http://waha.test'))
    monkeypatch.setattr(notify, 'async_session_factory', FakeSession)
    monkeypatch.setattr(notify, 'UserRepository', lambda session: SimpleNamespace(
        get_subscribers_by_ticker=AsyncMock(return_value=list(subscribers))))
    monkeypatch.setattr(notify, 'AlertLogRepository', lambda session: SimpleNamespace(log_attempt=AsyncMock()))
    monkeypatch.setattr(notify, 'get_redis_client', AsyncMock(return_value=redis))
    monkeypatch.setattr(notify, 'get_http_client', lambda: SimpleNamespace(post=post))
    monkeypatch.setattr(broadcast_service.BroadcastService, 'broadcast_multichannel', fanout)
    return SimpleNamespace(redis=redis, posts=posts, fanout=fanout, subscribers=subscribers)


def state(document):
    return {'document': document, 'wa_formatted_message': 'isi berita', 'recommendation_class': 'BUY'}


async def test_article_skips_groups_but_keeps_feed_and_cooldown(pipeline):
    result = await notify.notification_node(state(doc()))
    assert result == {'notified_subscribers_count': 0} and pipeline.posts == []
    assert pipeline.fanout.await_args.kwargs['channels'] == ['telegram', 'discord', 'website']
    assert pipeline.fanout.await_args.kwargs['category'] == 'idx'
    assert pipeline.redis.data['ticker_wa_sent_24h:BBCA'] == '1'


async def test_personal_subscriber_still_gets_the_alert(pipeline):
    pipeline.subscribers.append('628111')
    result = await notify.notification_node(state(doc('AAPL', 'Apple raises guidance', 'YAHOO_FINANCE')))
    assert result == {'notified_subscribers_count': 1} and pipeline.posts == ['628111@c.us']
    assert pipeline.fanout.await_args.kwargs['category'] == 'us'


async def test_subscribe_command_typed_in_a_group_does_not_reopen_it(pipeline):
    pipeline.subscribers.extend([IDX_GROUP, US_GROUP, '628111'])
    await notify.notification_node(state(doc()))
    assert pipeline.posts == ['628111@c.us']


async def test_failed_personal_alert_leaves_no_cooldown(pipeline, monkeypatch):
    pipeline.subscribers.append('628111')
    failing = AsyncMock(return_value=SimpleNamespace(status_code=500, text='down'))
    monkeypatch.setattr(notify, 'get_http_client', lambda: SimpleNamespace(post=failing))
    await notify.notification_node(state(doc()))
    assert 'ticker_wa_sent_24h:BBCA' not in pipeline.redis.data


async def test_formatter_stores_the_market(monkeypatch):
    create = AsyncMock(return_value=SimpleNamespace(id=1))
    monkeypatch.setattr(formatter, 'async_session_factory', FakeSession)
    monkeypatch.setattr(formatter, 'EventRepository', lambda session: SimpleNamespace(
        get_by_hash=AsyncMock(return_value=None), create=create))
    monkeypatch.setattr(formatter, 'format_wa_alert_message', lambda **kwargs: 'pesan')
    await formatter.wa_formatter_node({'document': doc(), 'event_hash': 'h', 'rating_score': 80})
    assert create.await_args.kwargs['extracted_json']['market'] == 'idx'
    assert create.await_args.kwargs['extracted_json']['rating_score'] == 80


@pytest.fixture
def job(monkeypatch):
    redis, send = FakeRedis(), AsyncMock(return_value=SimpleNamespace(status='success'))
    monkeypatch.setattr('app.utils.redis.get_redis_client', AsyncMock(return_value=redis))
    monkeypatch.setattr(digest, 'build_market_digest', AsyncMock(return_value='ringkasan'))
    monkeypatch.setattr(broadcast_service.BroadcastService, 'broadcast_multichannel', send)
    return SimpleNamespace(redis=redis, send=send)


async def test_digest_job_sends_once_per_day(job):
    first = await scheduler.scheduled_market_digest('idx', MONDAY)
    second = await scheduler.scheduled_market_digest('idx', MONDAY)
    assert first['dispatched'] and second == {'dispatched': False, 'reason': 'already_sent_today'}
    job.send.assert_awaited_once()
    assert job.send.await_args.kwargs['channels'] == ['whatsapp']


async def test_digest_job_skips_weekend_empty_news_and_retries_after_failure(job, monkeypatch):
    saturday = await scheduler.scheduled_market_digest('idx', MONDAY - timedelta(days=2))
    assert saturday['reason'] == 'weekend'
    job.send.return_value = SimpleNamespace(status='failed')
    assert not (await scheduler.scheduled_market_digest('idx', MONDAY))['dispatched']
    assert job.redis.data == {}
    job.send.reset_mock()
    monkeypatch.setattr(digest, 'build_market_digest', AsyncMock(return_value=None))
    assert (await scheduler.scheduled_market_digest('us', MONDAY))['reason'] == 'no_important_news'
    job.send.assert_not_awaited()


def test_digest_jobs_run_at_the_agreed_wib_times():
    jobs = {j.id: str(j.trigger) for j in scheduler.scheduler.get_jobs()}
    assert "hour='1', minute='15'" in jobs['idx_daily_digest']
    assert "hour='13', minute='0'" in jobs['us_daily_digest']


async def test_unset_us_group_never_falls_back_to_the_idx_group(monkeypatch):
    svc = broadcast_service.BroadcastService()
    monkeypatch.setattr(broadcast_service, 'settings', SimpleNamespace(
        BROADCAST_CHAT_ID=IDX_GROUP, BROADCAST_CHAT_ID_SP500=None))
    monkeypatch.setattr(svc, 'get_active_channels_config', AsyncMock(return_value={}))
    send = AsyncMock()
    svc.waha_client = SimpleNamespace(send_text=send)
    result = await svc.send_whatsapp('ringkasan Ternak Automation', category='us')
    assert not result.delivered
    send.assert_not_awaited()


async def test_generic_broadcast_sends_the_digest_or_nothing(monkeypatch):
    svc = broadcast_service.BroadcastService()
    sent = AsyncMock(return_value=broadcast_service.BroadcastChannelResult(delivered=True))
    monkeypatch.setattr(svc, 'send_whatsapp', sent)
    monkeypatch.setattr(digest, 'build_market_digest', AsyncMock(return_value='ringkas Ternak Automation'))
    result = await svc.broadcast_multichannel(category='idx', channels=['whatsapp'])
    assert result.status == 'success' and result.news_analysis == 'ringkas Ternak Automation'
    sent.reset_mock()
    monkeypatch.setattr(digest, 'build_market_digest', AsyncMock(return_value=None))
    empty = await svc.broadcast_multichannel(category='us', channels=['whatsapp', 'website'])
    assert empty.status == 'failed' and empty.platforms_dispatched == {}
    sent.assert_not_awaited()


async def test_sector_pipeline_only_messages_the_announcements_group(monkeypatch):
    svc = sector_service.SectorIntelligenceService()
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(sector_service, 'settings', SimpleNamespace(
        BROADCAST_CHAT_ID=IDX_GROUP, BROADCAST_CHAT_ID_SP500=US_GROUP, BROADCAST_CHAT_ID_ANNOUNCEMENTS='news@g.us'))
    monkeypatch.setattr(svc, 'waha_client', SimpleNamespace(send_text=send))
    monkeypatch.setattr(svc, 'get_live_commodities_movement_id', AsyncMock(return_value='harga'))
    monkeypatch.setattr(svc, 'format_ternak_news_wa_message', lambda *a, **k: 'komoditas')
    status = await svc.dispatch_waha_sector_alerts([object()], [object()], [object()])
    assert [c.args[0] for c in send.await_args_list] == ['news@g.us']
    assert status == {'idx_sent': False, 'us_sent': False, 'ternak_news_sent': True}


def test_group_endpoints_are_off_and_scrapers_need_admin(monkeypatch):
    app = FastAPI()
    for module in (idx, us, sectors):
        run = AsyncMock(side_effect=AssertionError('pipeline must not start'))
        monkeypatch.setattr(module, 'sector_service', SimpleNamespace(run_full_sector_pipeline=run))
        app.include_router(module.router)
    client = TestClient(app)
    assert client.post('/api/v1/idx/broadcast').status_code == 404
    assert client.post('/api/v1/us/broadcast').status_code == 404
    for path in ('/api/v1/us/scrapers/run', '/api/v1/idx/scrapers/run', '/api/v1/sectors/scrape-and-analyze'):
        assert client.post(path, params={'broadcast': 'true'}).status_code == 401
