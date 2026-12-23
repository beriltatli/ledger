"""Database-level guard: a transaction whose debits and credits differ cannot be committed.

A CHECK constraint sees one row, but balance is a property of a *set* of rows that is only
complete at COMMIT. Both implementations therefore defer the check until then:

* PostgreSQL: a DEFERRABLE INITIALLY DEFERRED constraint trigger.
* SQLite: it has no deferred triggers, but it does have deferred foreign keys. Row triggers keep a
  running imbalance per transaction, and that column references a table whose only row is 0.
  At COMMIT any other value is a foreign key violation.

Every entry has a positive amount on exactly one side, so "balanced" also implies at least one
debit and one credit, i.e. two or more entries.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels = None
depends_on = None

POSTGRES_UP = [
    """
    CREATE FUNCTION ledger_assert_balanced() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE
        tx_id integer;
        imbalance numeric;
    BEGIN
        -- OLD is null on INSERT and NEW is null on DELETE; an UPDATE may touch two transactions.
        FOREACH tx_id IN ARRAY ARRAY[OLD.transaction_id, NEW.transaction_id] LOOP
            SELECT COALESCE(SUM(debit_minor), 0) - COALESCE(SUM(credit_minor), 0)
              INTO imbalance FROM entries WHERE transaction_id = tx_id;
            IF imbalance <> 0 THEN
                RAISE EXCEPTION 'transaction % is unbalanced by %', tx_id, imbalance
                    USING ERRCODE = 'check_violation';
            END IF;
        END LOOP;
        RETURN NULL;
    END $$
    """,
    """
    CREATE CONSTRAINT TRIGGER entries_balanced
    AFTER INSERT OR UPDATE OR DELETE ON entries
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION ledger_assert_balanced()
    """,
]
POSTGRES_DOWN = [
    "DROP TRIGGER entries_balanced ON entries",
    "DROP FUNCTION ledger_assert_balanced()",
]

SQLITE_UP = [
    "CREATE TABLE _guard_zero (value INTEGER PRIMARY KEY CHECK (value = 0))",
    "INSERT INTO _guard_zero (value) VALUES (0)",
    """
    CREATE TABLE _guard_imbalance (
        transaction_id INTEGER PRIMARY KEY,
        amount INTEGER NOT NULL REFERENCES _guard_zero (value) DEFERRABLE INITIALLY DEFERRED
    )
    """,
    """
    CREATE TRIGGER transactions_guard_insert AFTER INSERT ON transactions BEGIN
        INSERT INTO _guard_imbalance (transaction_id, amount) VALUES (NEW.id, 0);
    END
    """,
    """
    CREATE TRIGGER transactions_guard_delete AFTER DELETE ON transactions BEGIN
        DELETE FROM _guard_imbalance WHERE transaction_id = OLD.id;
    END
    """,
    """
    CREATE TRIGGER entries_guard_insert AFTER INSERT ON entries BEGIN
        UPDATE _guard_imbalance SET amount = amount + NEW.debit_minor - NEW.credit_minor
         WHERE transaction_id = NEW.transaction_id;
    END
    """,
    """
    CREATE TRIGGER entries_guard_delete AFTER DELETE ON entries BEGIN
        UPDATE _guard_imbalance SET amount = amount - OLD.debit_minor + OLD.credit_minor
         WHERE transaction_id = OLD.transaction_id;
    END
    """,
    """
    CREATE TRIGGER entries_guard_update AFTER UPDATE ON entries BEGIN
        UPDATE _guard_imbalance SET amount = amount - OLD.debit_minor + OLD.credit_minor
         WHERE transaction_id = OLD.transaction_id;
        UPDATE _guard_imbalance SET amount = amount + NEW.debit_minor - NEW.credit_minor
         WHERE transaction_id = NEW.transaction_id;
    END
    """,
]
SQLITE_DOWN = [
    "DROP TRIGGER entries_guard_update",
    "DROP TRIGGER entries_guard_delete",
    "DROP TRIGGER entries_guard_insert",
    "DROP TRIGGER transactions_guard_delete",
    "DROP TRIGGER transactions_guard_insert",
    "DROP TABLE _guard_imbalance",
    "DROP TABLE _guard_zero",
]


def _run(postgres: list[str], sqlite: list[str]) -> None:
    dialect = op.get_bind().dialect.name
    for statement in postgres if dialect == "postgresql" else sqlite:
        op.execute(statement)


def upgrade() -> None:
    _run(POSTGRES_UP, SQLITE_UP)


def downgrade() -> None:
    _run(POSTGRES_DOWN, SQLITE_DOWN)
