"""drop_psp_and_der_columns

Revision ID: c3d1f8a29b04
Revises: 8b57d4021e1a
Create Date: 2026-10-21 14:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c3d1f8a29b04'
down_revision: Union[str, None] = '8b57d4021e1a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column('emiten_profiles', 'der_ratio')
    op.drop_column('emiten_profiles', 'controlling_shareholder')
    op.drop_column('emiten_profiles', 'controlling_percentage')


def downgrade() -> None:
    op.add_column('emiten_profiles', sa.Column('der_ratio', sa.Numeric(precision=6, scale=2), nullable=True))
    op.add_column('emiten_profiles', sa.Column('controlling_shareholder', sa.String(length=250), nullable=True))
    op.add_column('emiten_profiles', sa.Column('controlling_percentage', sa.Numeric(precision=5, scale=2), nullable=True))
