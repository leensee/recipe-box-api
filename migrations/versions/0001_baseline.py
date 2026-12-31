"""baseline

Revision ID: 0001
Revises: 
Create Date: 2026-12-24 10:08:51.710031

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE recipes (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL UNIQUE,
            ingredients TEXT NOT NULL,
            instructions TEXT NOT NULL DEFAULT '',
            is_public INTEGER NOT NULL DEFAULT 1,
            owner_id INTEGER
        );
        """
    )
    op.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user'
        );
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX users_username_nocase
            ON users (username COLLATE NOCASE);
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX users_email_nocase
            ON users (email COLLATE NOCASE);
        """
    )


def downgrade():
    op.execute("DROP TABLE recipes;")
    op.execute("DROP TABLE users;")
