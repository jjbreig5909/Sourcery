"""Add the skeletal Corkboard state."""

from alembic import op

from sourcery.models import Base


revision = "0002_corkboard_stretch"
down_revision = "0001_m0_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    bind = op.get_bind()
    for table_name in ("thread_pulls", "corkboard_edges", "corkboard_cards", "corkboards", "entities"):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)
