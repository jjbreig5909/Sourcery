"""Add the M2A source feed and durable job queue."""

from alembic import op

from sourcery.models import Base


revision = "0005_overnight_spine"
down_revision = "0004_edge_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    for table_name in ("source_feeds", "jobs"):
        Base.metadata.tables[table_name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table_name in ("jobs", "source_feeds"):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)
