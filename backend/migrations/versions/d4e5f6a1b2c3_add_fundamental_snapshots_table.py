"""add_fundamental_snapshots_table

Revision ID: d4e5f6a1b2c3
Revises: c3d1f8a29b04
Create Date: 2026-10-28 06:18:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision: str = 'd4e5f6a1b2c3'
down_revision: Union[str, None] = 'c3d1f8a29b04'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'fundamental_snapshots',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('ticker', sa.String(length=15), nullable=False),
        sa.Column('market', sa.String(length=10), nullable=False),
        sa.Column('fundamental_hash', sa.String(length=64), nullable=False),
        sa.Column('price', sa.Float(), nullable=False),
        sa.Column('eps', sa.Float(), nullable=True),
        sa.Column('bvps', sa.Float(), nullable=True),
        sa.Column('pe_ratio', sa.Float(), nullable=True),
        sa.Column('forward_pe', sa.Float(), nullable=True),
        sa.Column('pbv_ratio', sa.Float(), nullable=True),
        sa.Column('peg_ratio', sa.Float(), nullable=True),
        sa.Column('roe_pct', sa.Float(), nullable=True),
        sa.Column('der_ratio', sa.Float(), nullable=True),
        sa.Column('net_margin_pct', sa.Float(), nullable=True),
        sa.Column('fcf', sa.Float(), nullable=True),
        sa.Column('dividend_yield_pct', sa.Float(), nullable=True),
        sa.Column('piotroski_f_score', sa.Integer(), nullable=True),
        sa.Column('altman_z_score', sa.Float(), nullable=True),
        sa.Column('altman_zone', sa.String(length=20), nullable=True),
        sa.Column('fair_value', sa.Float(), nullable=True),
        sa.Column('margin_of_safety_pct', sa.Float(), nullable=True),
        sa.Column('recommendation', sa.String(length=35), nullable=True),
        sa.Column('full_response_json', JSONB(), nullable=False),
        sa.Column('formatted_social_text', sa.Text(), nullable=False),
        sa.Column('data_source', sa.String(length=50), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_fundamental_snapshots_ticker', 'fundamental_snapshots', ['ticker'], unique=False)
    op.create_index('ix_fundamental_snapshots_market', 'fundamental_snapshots', ['market'], unique=False)
    op.create_index('ix_fundamental_ticker_market', 'fundamental_snapshots', ['ticker', 'market'], unique=False)
    op.create_index('ix_fundamental_hash', 'fundamental_snapshots', ['fundamental_hash'], unique=False)
    op.create_index('ix_fundamental_created_at', 'fundamental_snapshots', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_fundamental_created_at', table_name='fundamental_snapshots')
    op.drop_index('ix_fundamental_hash', table_name='fundamental_snapshots')
    op.drop_index('ix_fundamental_ticker_market', table_name='fundamental_snapshots')
    op.drop_index('ix_fundamental_snapshots_market', table_name='fundamental_snapshots')
    op.drop_index('ix_fundamental_snapshots_ticker', table_name='fundamental_snapshots')
    op.drop_table('fundamental_snapshots')
