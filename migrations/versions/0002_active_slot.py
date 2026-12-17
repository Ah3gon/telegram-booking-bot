"""Only one active booking per start time for a single specialist."""
from alembic import op
import sqlalchemy as sa

revision = "0002_active_slot"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "uq_bookings_active_slot", "bookings", ["date", "time"],
        unique=True, postgresql_where=sa.text("status = 'active'"),
    )


def downgrade():
    op.drop_index("uq_bookings_active_slot", table_name="bookings")
