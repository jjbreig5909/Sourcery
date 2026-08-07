"""Add durable Thread Watch receipts."""

from alembic import op

from sourcery.models import Base


revision = "0008_thread_watch"
down_revision = "0007_selective_ocr"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    for table_name in ("thread_watches", "thread_watch_runs"):
        Base.metadata.tables[table_name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table_name in ("thread_watch_runs", "thread_watches"):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)
