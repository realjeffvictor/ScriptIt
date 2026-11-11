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
        "subgenre": "VARCHAR(100)",
        "expected_duration": "VARCHAR(80)",
        "setting": "VARCHAR(200)",
        "historical_period": "VARCHAR(120)",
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
