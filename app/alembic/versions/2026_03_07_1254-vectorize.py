"""add fts vector to games

Revision ID: add_fts_to_games
Revises: add_level_discount_system
"""

from alembic import op

revision = "add_fts_to_games"
down_revision = "add_level_discount_system"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE games
        ADD COLUMN IF NOT EXISTS fts_vector tsvector
    """)

    op.execute("""
        UPDATE games SET fts_vector = (
            setweight(to_tsvector('russian', COALESCE(title, '')), 'A') ||
            setweight(to_tsvector('russian', COALESCE(full_description, '')), 'B')
        )
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION games_fts_update_trigger()
        RETURNS trigger AS $$
        BEGIN
            NEW.fts_vector :=
                setweight(to_tsvector('russian', COALESCE(NEW.title, '')), 'A') ||
                setweight(to_tsvector('russian', COALESCE(NEW.full_description, '')), 'B');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)

    op.execute("DROP TRIGGER IF EXISTS games_fts_trigger ON games")
    op.execute("""
        CREATE TRIGGER games_fts_trigger
        BEFORE INSERT OR UPDATE OF title, full_description ON games
        FOR EACH ROW EXECUTE FUNCTION games_fts_update_trigger()
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_games_fts_vector
        ON games USING gin(fts_vector)
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS games_fts_trigger ON games")
    op.execute("DROP FUNCTION IF EXISTS games_fts_update_trigger()")
    op.execute("DROP INDEX IF EXISTS idx_games_fts_vector")
    op.execute("ALTER TABLE games DROP COLUMN IF EXISTS fts_vector")
