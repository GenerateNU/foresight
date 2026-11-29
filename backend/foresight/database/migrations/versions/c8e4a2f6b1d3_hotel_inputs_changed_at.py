"""hotel inputs_changed_at

A recommendation snapshot is reused when nothing it was priced from changed
since it was made (decision 0092). For the hotel itself, that's its city and
coordinates; `hotels.inputs_changed_at` records when either last changed.

Existing hotels get NULL: nothing has changed since they were created, so no
snapshot is priced again because of this migration. A downgrade drops the
column.

Revision ID: c8e4a2f6b1d3
Revises: b6d2e8f4a1c9
Create Date: 2026-11-28 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c8e4a2f6b1d3'
down_revision: Union[str, None] = 'b6d2e8f4a1c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'hotels',
        sa.Column('inputs_changed_at', sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('hotels', 'inputs_changed_at')
