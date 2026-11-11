from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def migrate_existing_schema() -> None:
    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    if "projects" not in inspector.get_table_names():
        return

    existing_columns = {column["name"] for column in inspector.get_columns("projects")}
    additions = {
        "owner_id": "INTEGER REFERENCES users(id)",
        "subgenre": "VARCHAR(100)",
        "expected_duration": "VARCHAR(80)",
        "setting": "VARCHAR(200)",
        "historical_period": "VARCHAR(120)",
        "genres": "JSON NOT NULL DEFAULT '[]'",
        "production_scale": "VARCHAR(40)",
        "country": "VARCHAR(120)",
        "region": "VARCHAR(120)",
        "community": "VARCHAR(160)",
        "time_period": "VARCHAR(120)",
        "number_of_seasons": "INTEGER",
        "episodes_per_season": "INTEGER",
        "archived": "BOOLEAN NOT NULL DEFAULT 0",
        "progress": "INTEGER NOT NULL DEFAULT 0",
        "last_opened_at": "DATETIME",
        "logline": "TEXT",
        "premise": "TEXT",
        "theme": "TEXT",
        "synopsis": "TEXT",
        "screenplay_outline": "TEXT",
        "screenplay_notes": "TEXT",
        "production_overview": "TEXT",
        "shot_list": "TEXT",
        "storyboard_notes": "TEXT",
    }

    with engine.begin() as connection:
        for column, column_type in additions.items():
            if column not in existing_columns:
                connection.execute(text(f"ALTER TABLE projects ADD COLUMN {column} {column_type}"))

    if "characters" in inspector.get_table_names():
        existing_character_columns = {
            column["name"] for column in inspector.get_columns("characters")
        }
        character_additions = {
            "occupation": "VARCHAR(160)",
            "personality": "TEXT",
            "social_position": "VARCHAR(160)",
            "strengths": "TEXT",
            "motivations": "TEXT",
            "secrets": "TEXT",
            "relationships": "TEXT",
            "conflict": "TEXT",
            "character_function": "VARCHAR(240)",
        }
        with engine.begin() as connection:
            for column, column_type in character_additions.items():
                if column not in existing_character_columns:
                    connection.execute(text(f"ALTER TABLE characters ADD COLUMN {column} {column_type}"))

    if "story_document_versions" in inspector.get_table_names():
        existing_version_columns = {
            column["name"] for column in inspector.get_columns("story_document_versions")
        }
        with engine.begin() as connection:
            for column in ("characters", "character_links"):
                if column not in existing_version_columns:
                    connection.execute(
                        text(f"ALTER TABLE story_document_versions ADD COLUMN {column} JSON NOT NULL DEFAULT '[]'")
                    )
