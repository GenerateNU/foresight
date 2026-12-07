"""one unfinished job per kind

A paid Render plan starts the new instance before stopping the old, and both
run the scheduler. `_queue` reads, then inserts, so two checks at once could
both queue the same job. A partial unique index on `jobs (hotel_id, kind)`,
for queued or running jobs of every kind but file uploads, makes the database
refuse the second (decision 0100).

A hotel that already has two unfinished jobs of one kind would stop the index
being built, so the older ones are failed first. None exist today. A
downgrade drops the index; the failed jobs stay failed.

Revision ID: 6bd3ac930152
Revises: c8e4a2f6b1d3
Create Date: 2026-12-07 14:47:52.657667

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6bd3ac930152'
down_revision: Union[str, None] = 'c8e4a2f6b1d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Statuses and kinds are stored by name.
UNFINISHED_NON_FILE_JOB = (
    "status IN ('QUEUED', 'RUNNING') "
    "AND kind NOT IN ('RESERVATIONS', 'CANCELLATIONS', 'ACTUAL_FORECAST')"
)


def upgrade() -> None:
    op.execute(
        f"""
        UPDATE jobs SET status = 'FAILED', finished_at = now(),
            error = 'a duplicate of a newer unfinished job; start it again'
        WHERE {UNFINISHED_NON_FILE_JOB}
          AND EXISTS (
            SELECT 1 FROM jobs AS newer
            WHERE newer.hotel_id = jobs.hotel_id
              AND newer.kind = jobs.kind
              AND newer.id > jobs.id
              AND newer.status IN ('QUEUED', 'RUNNING')
          )
        """
    )
    op.create_index(
        'uq_jobs_one_unfinished_per_kind',
        'jobs',
        ['hotel_id', 'kind'],
        unique=True,
        postgresql_where=sa.text(UNFINISHED_NON_FILE_JOB),
    )


def downgrade() -> None:
    op.drop_index(
        'uq_jobs_one_unfinished_per_kind',
        table_name='jobs',
        postgresql_where=sa.text(UNFINISHED_NON_FILE_JOB),
    )
