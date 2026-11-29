"""002 - Ahmet Yiğit Günay: Ortalama Malzeme Fiyatı SQL Görünümü (vw_ingredient_price_summary)

Revision ID: 002_market_price_refresh_view
Revises: 001_initial_full_schema
Create Date: 2026-11-29
"""
from typing import Sequence, Union
from alembic import op

revision: str = "002_market_price_refresh_view"
down_revision: Union[str, None] = "001_initial_full_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE VIEW IF NOT EXISTS vw_ingredient_price_summary AS
        SELECT
            mp.ingredient_id AS ingredient_id,
            i.name AS ingredient_name,
            mp.normalized_unit AS unit,
            ROUND(AVG(mp.normalized_unit_price), 2) AS avg_unit_price,
            ROUND(MIN(mp.normalized_unit_price), 2) AS min_unit_price,
            ROUND(MAX(mp.normalized_unit_price), 2) AS max_unit_price,
            COUNT(mp.id) AS sample_count,
            MAX(mp.scraped_at) AS latest_scraped_at
        FROM market_products mp
        INNER JOIN ingredients i ON i.id = mp.ingredient_id
        WHERE mp.ingredient_id IS NOT NULL
        GROUP BY mp.ingredient_id, i.name, mp.normalized_unit;
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS vw_ingredient_price_summary;")
