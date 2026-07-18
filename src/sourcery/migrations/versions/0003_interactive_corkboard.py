"""Make Corkboard pins idempotent."""

from alembic import op


revision = "0003_interactive_corkboard"
down_revision = "0002_corkboard_stretch"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_corkboard_cards_board_page "
        "ON corkboard_cards (corkboard_id, page_id) WHERE page_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_corkboard_cards_board_entity "
        "ON corkboard_cards (corkboard_id, entity_id) WHERE entity_id IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_corkboard_cards_board_entity")
    op.execute("DROP INDEX IF EXISTS uq_corkboard_cards_board_page")
