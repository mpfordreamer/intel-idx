"""add_custom_metrics_to_realtime_quotes

Revision ID: f1a2b3c4d5e6
Revises: e5f6a7b8c9d0
Create Date: 2026-11-04 19:35:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision: str = 'f1a2b3c4d5e6'
down_revision: Union[str, None] = 'e5f6a7b8c9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Statement 1: Create realtime_market_quotes table if not exists (single statement, no multi-command semicolon)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS realtime_market_quotes (
            ticker VARCHAR(15) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            market VARCHAR(15) NOT NULL,
            sector VARCHAR(100),
            sub_industry VARCHAR(100),
            price FLOAT NOT NULL,
            change_pct FLOAT NOT NULL,
            change_value FLOAT,
            currency VARCHAR(5) NOT NULL DEFAULT 'USD',
            high_24h FLOAT,
            low_24h FLOAT,
            high_52w FLOAT,
            low_52w FLOAT,
            open_price FLOAT,
            previous_close FLOAT,
            market_cap VARCHAR(100),
            pe_ratio FLOAT,
            forward_pe FLOAT,
            peg_ratio FLOAT,
            pbv_ratio FLOAT,
            roe_pct FLOAT,
            der_ratio FLOAT,
            net_margin_pct FLOAT,
            dividend_yield_pct FLOAT,
            recommendation VARCHAR(50),
            moat VARCHAR(50),
            conglomerate VARCHAR(100),
            congress_trades_count INTEGER NOT NULL DEFAULT 0,
            sparkline_points JSONB NOT NULL DEFAULT '[]'::jsonb,
            custom_metrics JSONB DEFAULT '[]'::jsonb,
            source VARCHAR(50) NOT NULL DEFAULT 'finnhub_yahoo',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        )
        """
    )

    # Statement 2: Ensure custom_metrics column exists (atomic DDL)
    op.execute(
        "ALTER TABLE realtime_market_quotes ADD COLUMN IF NOT EXISTS custom_metrics JSONB DEFAULT '[]'::jsonb"
    )

    # Statement 3: Widen market_cap column to VARCHAR(100) (atomic DDL)
    op.execute(
        "ALTER TABLE realtime_market_quotes ALTER COLUMN market_cap TYPE VARCHAR(100)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE realtime_market_quotes DROP COLUMN IF EXISTS custom_metrics")
