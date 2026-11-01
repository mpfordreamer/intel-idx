"""add_emiten_profiles_table

Revision ID: 8b57d4021e1a
Revises: 7a46e3036a3b
Create Date: 2026-10-21 14:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '8b57d4021e1a'
down_revision: Union[str, None] = '7a46e3036a3b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'emiten_profiles',
        sa.Column('ticker', sa.String(length=10), nullable=False),
        sa.Column('company_name', sa.String(length=250), nullable=False),
        sa.Column('konglomerat_group', sa.String(length=100), nullable=True),
        sa.Column('sector', sa.String(length=100), nullable=False),
        sa.Column('sub_sector', sa.String(length=150), nullable=False),
        sa.Column('kbli_code', sa.String(length=10), nullable=True),
        sa.Column('market_cap_tier', sa.String(length=30), nullable=False, server_default='TIER_3_SMALL_CAP'),
        sa.Column('der_ratio', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('controlling_shareholder', sa.String(length=250), nullable=True),
        sa.Column('controlling_percentage', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('is_syariah', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('last_corporate_action', sa.String(length=250), nullable=True),
        sa.Column('business_summary', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('ticker')
    )
    op.create_index('ix_emiten_profiles_konglomerat', 'emiten_profiles', ['konglomerat_group'], unique=False)
    op.create_index('ix_emiten_profiles_sector', 'emiten_profiles', ['sector'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_emiten_profiles_sector', table_name='emiten_profiles')
    op.drop_index('ix_emiten_profiles_konglomerat', table_name='emiten_profiles')
    op.drop_table('emiten_profiles')
