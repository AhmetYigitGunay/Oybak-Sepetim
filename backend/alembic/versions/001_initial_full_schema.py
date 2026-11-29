"""001 - Çekirdek kullanıcı, anket, malzeme/tarif ve tam şema başlangıç göçü (Onur, Yunus, Ahmet, Ali Efe)

Revision ID: 001_initial_full_schema
Revises: None
Create Date: 2026-11-29
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "001_initial_full_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Onur Oybak: users & survey_questions
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "survey_questions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("mood", sa.String(50), nullable=False),
        sa.Column("question_text", sa.String(500), nullable=False),
        sa.Column("options_json", sa.JSON(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
    )

    op.create_table(
        "survey_answers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("survey_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mood", sa.String(50), nullable=False),
        sa.Column("answer_json", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_survey_answers_user_id", "survey_answers", ["user_id"])

    # 2. Yunus Emre Çatakkaya: ingredients, recipes, recipe_ingredients, recipe_steps, cooking_sessions
    op.create_table(
        "ingredients",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("canonical", sa.String(120), nullable=False, unique=True),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("allergen_tags", sa.JSON(), nullable=False),
        sa.Column("is_pantry_staple", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.create_index("ix_ingredients_canonical", "ingredients", ["canonical"], unique=True)

    op.create_table(
        "recipes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("servings", sa.Integer(), nullable=False),
        sa.Column("prep_min", sa.Integer(), nullable=False),
        sa.Column("difficulty", sa.String(30), nullable=False),
        sa.Column("calories", sa.Integer(), nullable=False),
        sa.Column("image_emoji", sa.String(16), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
    )
    op.create_index("ix_recipes_title", "recipes", ["title"])
    op.create_index("ix_recipes_category", "recipes", ["category"])

    op.create_table(
        "recipe_ingredients",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("recipe_id", sa.Integer(), sa.ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), sa.ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("is_optional", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.create_index("ix_recipe_ingredients_ingredient_id", "recipe_ingredients", ["ingredient_id"])
    op.create_index("ix_recipe_ingredients_recipe_id", "recipe_ingredients", ["recipe_id"])

    op.create_table(
        "recipe_steps",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("recipe_id", sa.Integer(), sa.ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_no", sa.Integer(), nullable=False),
        sa.Column("instruction", sa.Text(), nullable=False),
        sa.Column("timer_sec", sa.Integer(), nullable=True),
        sa.Column("tip", sa.String(500), nullable=True),
    )
    op.create_index("ix_recipe_steps_recipe_step", "recipe_steps", ["recipe_id", "step_no"])

    # Onur: blacklist_items (ingredients & recipes FK içerir)
    op.create_table(
        "blacklist_items",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), sa.ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=True),
        sa.Column("recipe_id", sa.Integer(), sa.ForeignKey("recipes.id", ondelete="CASCADE"), nullable=True),
        sa.Column("allergen_tag", sa.String(80), nullable=True),
        sa.Column("reason", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_blacklist_items_user_id", "blacklist_items", ["user_id"])

    # 3. Ahmet Yiğit Günay: markets, market_products, ingredient_prices
    op.create_table(
        "markets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("base_url", sa.String(300), nullable=False),
        sa.Column("logo_badge", sa.String(24), nullable=False),
    )

    op.create_table(
        "market_products",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("market_id", sa.Integer(), sa.ForeignKey("markets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), sa.ForeignKey("ingredients.id", ondelete="SET NULL"), nullable=True),
        sa.Column("raw_name", sa.String(250), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("unit_size", sa.String(60), nullable=False),
        sa.Column("normalized_unit_price", sa.Float(), nullable=False),
        sa.Column("normalized_unit", sa.String(20), nullable=False),
        sa.Column("match_confidence", sa.Float(), nullable=False),
        sa.Column("scraped_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_market_products_raw_name", "market_products", ["raw_name"])
    op.create_index("ix_market_products_ingredient_scraped", "market_products", ["ingredient_id", "scraped_at"])

    op.create_table(
        "ingredient_prices",
        sa.Column("ingredient_id", sa.Integer(), sa.ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("avg_unit_price", sa.Float(), nullable=False),
        sa.Column("min_unit_price", sa.Float(), nullable=False),
        sa.Column("max_unit_price", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 4. Ali Efe Ayhan: recipe_mood_tags & recommendation_logs
    op.create_table(
        "recipe_mood_tags",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("recipe_id", sa.Integer(), sa.ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mood", sa.String(50), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
    )
    op.create_index("ix_recipe_mood_tags_recipe_mood", "recipe_mood_tags", ["recipe_id", "mood"])

    op.create_table(
        "recommendation_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_json", sa.JSON(), nullable=False),
        sa.Column("result_ids", sa.JSON(), nullable=False),
        sa.Column("chosen_id", sa.Integer(), sa.ForeignKey("recipes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("feedback", sa.Integer(), nullable=True),
        sa.Column("feedback_note", sa.String(300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recommendation_logs_user_id", "recommendation_logs", ["user_id"])

    # 5. Yunus Emre Çatakkaya: cooking_sessions
    op.create_table(
        "cooking_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipe_id", sa.Integer(), sa.ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("current_step", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("qa_history_json", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_cooking_sessions_user_id", "cooking_sessions", ["user_id"])


def downgrade() -> None:
    op.drop_table("cooking_sessions")
    op.drop_table("recommendation_logs")
    op.drop_table("recipe_mood_tags")
    op.drop_table("ingredient_prices")
    op.drop_table("market_products")
    op.drop_table("markets")
    op.drop_table("blacklist_items")
    op.drop_table("recipe_steps")
    op.drop_table("recipe_ingredients")
    op.drop_table("recipes")
    op.drop_table("ingredients")
    op.drop_table("survey_answers")
    op.drop_table("survey_questions")
    op.drop_table("users")
