"""Opt-in market fixtures: no application startup, dotenv, DB, or live HTTP."""

import copy
import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest


@pytest.fixture
def market_backend(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from pydantic import BaseModel

    root = Path(__file__).resolve().parents[1] / 'app'

    def module(name, **attributes):
        item = ModuleType(name)
        item.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, item)
        return item

    for name, directory in (
        ('app', root), ('app.services', root / 'services'),
        ('app.schemas', root / 'schemas'), ('app.routers', root / 'routers'),
        ('app.utils', root / 'utils'), ('app.repositories', root / 'repositories'),
    ):
        module(name, __path__=[str(directory)])

    def reject_io(*args, **kwargs):
        raise AssertionError('Unmocked market fixture I/O')

    class Logger:
        def __getattr__(self, name):
            return lambda *args, **kwargs: None

    class LegacyService:
        def __getattr__(self, name):
            return reject_io

    module('app.config', get_settings=reject_io)
    module('app.utils.logger', get_logger=lambda name: Logger())
    module('app.utils.db_session', async_session_factory=reject_io)
    module('app.utils.redis', get_redis_client=AsyncMock(side_effect=reject_io))
    module('app.utils.http_client', get_http_client=reject_io)
    module('app.repositories.realtime_quote_repository', RealtimeQuoteRepository=LegacyService)
    module('app.repositories.fundamental_repository', FundamentalRepository=LegacyService)
    module('app.services.sector_mapping', IDX_TAXONOMY={}, SP500_TAXONOMY={})
    circuit = SimpleNamespace(can_execute=AsyncMock(return_value=True),
                              record_success=AsyncMock(), record_failure=AsyncMock())
    module('app.utils.circuit_breaker', CircuitBreaker=circuit)
    storage = {}

    async def cache_get(key):
        return copy.deepcopy(storage.get(key))

    async def cache_set(key, value, **kwargs):
        storage[key] = copy.deepcopy(value)

    cache = SimpleNamespace(
        get_cached=AsyncMock(side_effect=cache_get), set_cached=AsyncMock(side_effect=cache_set),
        acquire_pacing=AsyncMock(), is_chart_circuit_available=lambda: True,
        record_chart_success=lambda: None, record_chart_429=lambda **kwargs: None,
    )
    module('app.utils.yahoo_rate_limiter', YahooRateLimiterAndCache=cache,
           YahooCrumbManager=SimpleNamespace(get_crumb_and_cookies=AsyncMock(return_value=(None, None))),
           TTL_1D_CHART=120, TTL_HISTORICAL_CHART=14400,
           is_equity_weekend_closed=lambda now_utc=None: False)

    def load(name, file):
        spec = importlib.util.spec_from_file_location(name, root / file)
        item = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, item)
        spec.loader.exec_module(item)
        return item

    schema = load('app.schemas.market_data_schema', 'schemas/market_data_schema.py')
    data = load('app.services.market_data_service', 'services/market_data_service.py')
    scraper = load('app.services.fundamental_scraper', 'services/fundamental_scraper.py')
    us = load('app.services.us_stock_service', 'services/us_stock_service.py')
    monkeypatch.setattr(us, 'CSV_PATH', tmp_path / 'market-universe.csv')
    overview = load('app.services.market_overview_service', 'services/market_overview_service.py')

    for name in ('sector_schema', 'fundamental_schema', 'top_down_schema', 'council_schema'):
        item = module(f'app.schemas.{name}')
        def schema_attr(attribute, target=item):
            if attribute.startswith('__'):
                raise AttributeError(attribute)
            model = type(attribute, (BaseModel,), {'__module__': target.__name__})
            setattr(target, attribute, model)
            return model
        item.__getattr__ = schema_attr
    for name, attribute in (
        ('sector_service', 'SectorIntelligenceService'), ('ihsg_service', 'IHSGDossierService'),
        ('fundamental_service', 'FundamentalAIService'), ('idx_stock_service', 'IDXStockService'),
        ('macro_service', 'MacroService'), ('trading_council_service', 'TradingCouncilService'),
    ):
        module(f'app.services.{name}', **{attribute: LegacyService})
    idx_router = load('app.routers.idx', 'routers/idx.py')
    us_router = load('app.routers.us', 'routers/us.py')
    macro_router = load('app.routers.macro', 'routers/macro.py')
    app = FastAPI()
    app.include_router(idx_router.router)
    app.include_router(us_router.router)
    app.include_router(macro_router.router)
    return SimpleNamespace(schema=schema, data=data, scraper=scraper, us=us, overview=overview,
                           app=app, cache=cache, storage=storage, circuit=circuit,
                           idx_router=idx_router, us_router=us_router, macro_router=macro_router,
                           tmp_path=tmp_path)
