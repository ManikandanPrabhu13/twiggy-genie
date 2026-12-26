"""Add persistent checkout_confirmations table for single-use confirmation IDs."""

from alembic import op
import sqlalchemy as sa

revision = "checkout_confirmations"
down_revision = "initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "checkout_confirmations",
        sa.Column("confirmation_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("cart_id", sa.Integer(), nullable=False),
        sa.Column("total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "total >= 0",
            name=op.f("ck_checkout_confirmations_nonnegative_checkout_confirmation_total"),
        ),
        sa.ForeignKeyConstraint(
            ["cart_id"],
            ["carts.id"],
            name=op.f("fk_checkout_confirmations_cart_id_carts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_checkout_confirmations_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("confirmation_id", name=op.f("pk_checkout_confirmations")),
    )
    op.create_index(
        "ix_checkout_confirmations_user_cart",
        "checkout_confirmations",
        ["user_id", "cart_id"],
        unique=False,
    )
    op.create_index(
        "ix_checkout_confirmations_expires_at",
        "checkout_confirmations",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_checkout_confirmations_expires_at", table_name="checkout_confirmations")
    op.drop_index("ix_checkout_confirmations_user_cart", table_name="checkout_confirmations")
    op.drop_table("checkout_confirmations")
