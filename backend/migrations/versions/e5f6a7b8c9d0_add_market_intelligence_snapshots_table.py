"""add_market_intelligence_snapshots_table

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a1b2c3
Create Date: 2026-10-30 15:20:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, None] = 'd4e5f6a1b2c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'market_intelligence_snapshots',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.Column('headline_recommendation', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column('news_analysis', sa.Text(), nullable=False),
        sa.Column('key_metrics', JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('platforms_delivered', JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('author', sa.String(length=100), nullable=False, server_default='Ternak Automation Autonomous Agent'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_snapshots_category_created_at', 'market_intelligence_snapshots', ['category', 'created_at'])
    op.create_index('ix_snapshots_recommendation', 'market_intelligence_snapshots', ['headline_recommendation'])
    op.create_index('ix_snapshots_category', 'market_intelligence_snapshots', ['category'])


def downgrade() -> None:
    op.drop_index('ix_snapshots_category', table_name='market_intelligence_snapshots')
    op.drop_index('ix_snapshots_recommendation', table_name='market_intelligence_snapshots')
    op.drop_index('ix_snapshots_category_created_at', table_name='market_intelligence_snapshots')
    op.drop_table('market_intelligence_snapshots')

