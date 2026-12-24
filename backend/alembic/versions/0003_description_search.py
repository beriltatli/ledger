"""Add a case- and diacritic-insensitive copy of the description, for search.

Columns are added in place: recreating the table on SQLite would drop the balance guard triggers.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels = None
depends_on = None

# A frozen copy of app.core.text.fold: migrations must not change when the application does.
_ASCII = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iissgguuoocc")


def upgrade() -> None:
    op.add_column(
        "transactions",
        sa.Column("description_search", sa.String(255), nullable=False, server_default=""),
    )
    table = sa.table(
        "transactions",
        sa.column("id", sa.Integer),
        sa.column("description", sa.String),
        sa.column("description_search", sa.String),
    )
    connection = op.get_bind()
    rows = connection.execute(sa.select(table.c.id, table.c.description)).all()
    if rows:
        connection.execute(
            table.update()
            .where(table.c.id == sa.bindparam("row_id"))
            .values(description_search=sa.bindparam("folded")),
            [
                {"row_id": i, "folded": " ".join(text.translate(_ASCII).lower().split())}
                for i, text in rows
            ],
        )


def downgrade() -> None:
    op.drop_column("transactions", "description_search")
