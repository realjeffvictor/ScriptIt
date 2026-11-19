import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.screenplay import (
    ImportPreviewRequest,
    ScreenplayUpdate,
    export_fountain,
    get_screenplay,
    list_versions,
    preview_import,
    restore_version,
    update_screenplay,
)
from app.database.base import Base
from app.models.phase1 import User
from app.models.project import ProductionType, Project


class ScreenplayAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        with self.db as db:
            self.user = User(name="Writer", email="writer@example.test", password_hash="test")
            db.add(self.user)
            db.flush()
            self.project = Project(
                owner_id=self.user.id,
                title="Test Script",
                production_type=ProductionType.FEATURE_FILM,
                genre="Drama",
                genres=["Drama"],
            )
            db.add(self.project)
            db.commit()
            self.project_id = self.project.id
            self.user_id = self.user.id

    def tearDown(self) -> None:
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_owner_can_save_restore_and_export_structured_script(self) -> None:
        initial = get_screenplay(self.project_id, self.db, self.user)
        self.assertEqual(initial["elements"][0]["type"], "scene_heading")

        elements = [
            {"id": "s1", "type": "scene_heading", "text": "int. house - day"},
            {"id": "a1", "type": "action", "text": "Mara opens the door."},
            {"id": "c1", "type": "character", "text": "mara"},
            {"id": "d1", "type": "dialogue", "text": "Who is there?"},
        ]
        update_screenplay(
            self.project_id,
            ScreenplayUpdate(
                elements=elements,
                title_page={"title": "Test Script"},
                settings={"include_title_page": True},
                source="manual",
                label="First draft",
            ),
            self.db,
            self.user,
        )
        self.assertEqual(
            get_screenplay(self.project_id, self.db, self.user)["elements"][0]["text"],
            "INT. HOUSE - DAY",
        )

        versions = list_versions(self.project_id, self.db, self.user)
        self.assertEqual(versions[0]["label"], "First draft")
        restore_version(self.project_id, versions[0]["id"], self.db, self.user)
        restored_versions = list_versions(self.project_id, self.db, self.user)
        self.assertEqual(restored_versions[0]["label"], "Restored from: First draft")
        self.assertIn("Before restoring: First draft", [item["label"] for item in restored_versions])
        self.assertIn("First draft", [item["label"] for item in restored_versions])
        fountain = export_fountain(self.project_id, self.db, self.user)
        self.assertIn("INT. HOUSE - DAY", fountain.body.decode())

        preview = preview_import(
            self.project_id,
            ImportPreviewRequest(text=(
                "Title: Road Home\nAuthor: Writer Name\n\n"
                "EXT. ROAD - NIGHT\nA car stops.\n\n@MARA\n(quietly)\nWait.\n\n> CUT TO:"
            )),
            self.db,
            self.user,
        )
        self.assertEqual(preview["title_page"]["title"], "Road Home")
        self.assertEqual(preview["title_page"]["author"], "Writer Name")
        self.assertEqual(
            [item["type"] for item in preview["elements"]],
            ["scene_heading", "action", "character", "parenthetical", "dialogue", "transition"],
        )

    def test_other_owner_cannot_read_the_screenplay(self) -> None:
        other_user = User(id=self.user_id + 1, name="Other", email="other@example.test", password_hash="test")
        with self.assertRaises(HTTPException) as raised:
            get_screenplay(self.project_id, self.db, other_user)
        self.assertEqual(raised.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
