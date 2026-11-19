import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.structure import (
    ApprovalRequest,
    SendToScreenplayRequest,
    WorkspaceUpdate,
    approve_structure,
    get_structure,
    send_to_screenplay,
    update_structure,
)
from app.database.base import Base
from app.models.phase1 import StoryBibleVersion, User
from app.models.project import ProductionType, Project


class StructureAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.user = User(name="Writer", email="structure@example.test", password_hash="test")
        self.other = User(name="Other", email="other@example.test", password_hash="test")
        self.db.add_all([self.user, self.other])
        self.db.flush()
        self.project = Project(
            owner_id=self.user.id,
            title="Structure Test",
            production_type=ProductionType.FEATURE_FILM,
            genre="Drama",
            genres=["Drama"],
        )
        self.db.add(self.project)
        self.db.flush()
        self.project_id = self.project.id
        self.user_id = self.user.id
        self.bible = StoryBibleVersion(
            project_id=self.project.id,
            version=1,
            snapshot={"sections": {"logline": "A test story."}, "characters": []},
        )
        self.db.add(self.bible)
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_owner_gate_and_approval_versioning(self) -> None:
        workspace = get_structure(self.project_id, self.db, self.user)
        self.assertTrue(workspace["bible_approved"])
        self.assertEqual(workspace["beat_status"], "not-started")
        with self.assertRaises(HTTPException) as denied:
            get_structure(self.project_id, self.db, self.other)
        self.assertEqual(denied.exception.status_code, 404)

        with self.assertRaises(HTTPException) as empty_approval:
            approve_structure(
                self.project_id, ApprovalRequest(document="beat-sheet"), self.db, self.user
            )
        self.assertEqual(empty_approval.exception.status_code, 409)

        update_structure(
            self.project_id,
            WorkspaceUpdate(changes={
                "beats": [{"id": "b1", "title": "Opening", "description": "A new world."}],
            }),
            self.db,
            self.user,
        )
        approved = approve_structure(
            self.project_id, ApprovalRequest(document="beat-sheet"), self.db, self.user
        )
        self.assertEqual(approved["document"], "beat-sheet")
        self.assertGreater(approved["version_id"], 0)
        self.db.add(StoryBibleVersion(
            project_id=self.project_id,
            version=2,
            snapshot={"sections": {"logline": "An updated canon."}, "characters": []},
        ))
        self.db.commit()
        reviewed = get_structure(self.project_id, self.db, self.user)
        self.assertTrue(reviewed["needs_review"])
        self.assertIn("beat-sheet", reviewed["needs_review_documents"])

    def test_structure_is_gated_without_an_approved_bible(self) -> None:
        project = Project(
            owner_id=self.user_id,
            title="Ungated Test",
            production_type=ProductionType.SHORT_FILM,
            genre="Drama",
            genres=["Drama"],
        )
        self.db.add(project)
        self.db.commit()
        response = get_structure(project.id, self.db, self.user)
        self.assertFalse(response["bible_approved"])
        self.assertIsNone(response["bible_version"])

    def test_approved_outline_sends_to_empty_screenplay(self) -> None:
        from app.api.v1.structure import get_structure

        get_structure(self.project_id, self.db, self.user)
        update_structure(
            self.project_id,
            WorkspaceUpdate(changes={
                "beats": [{"id": "b1", "title": "Opening", "description": "The story begins."}],
                "treatment": "The complete story unfolds.",
                "scenes": [{
                    "id": "s1", "heading": "EXT.", "location": "COAST", "time": "DAWN",
                    "what_happens": "A character finds a letter.", "characters": ["Mara"],
                }],
            }),
            self.db,
            self.user,
        )
        approve_structure(self.project_id, ApprovalRequest(document="beat-sheet"), self.db, self.user)
        approve_structure(self.project_id, ApprovalRequest(document="treatment"), self.db, self.user)
        approve_structure(self.project_id, ApprovalRequest(document="outline"), self.db, self.user)
        sent = send_to_screenplay(
            self.project_id, SendToScreenplayRequest(), self.db, self.user
        )
        self.assertEqual(sent["scene_count"], 1)
        from app.api.v1.screenplay import get_screenplay
        script = get_screenplay(self.project_id, self.db, self.user)
        self.assertEqual(script["elements"][0]["text"], "EXT. COAST DAWN")
        self.assertEqual(script["elements"][1]["text"], "A character finds a letter.")

    def test_outline_send_requires_approval_and_never_overwrites(self) -> None:
        from app.api.v1.screenplay import get_screenplay, ScreenplayUpdate, update_screenplay
        from app.api.v1.structure import _workspace

        update_structure(
            self.project_id,
            WorkspaceUpdate(changes={
                "beats": [{"id": "b1", "title": "Opening", "description": "The story begins."}],
                "treatment": "The complete story unfolds.",
                "scenes": [{
                    "id": "s1", "heading": "EXT.", "location": "COAST", "time": "DAWN",
                    "what_happens": "A character finds a letter.", "characters": ["Mara"],
                }],
            }),
            self.db,
            self.user,
        )
        with self.assertRaises(HTTPException) as blocked:
            send_to_screenplay(self.project_id, SendToScreenplayRequest(), self.db, self.user)
        self.assertEqual(blocked.exception.status_code, 409)

        approve_structure(self.project_id, ApprovalRequest(document="beat-sheet"), self.db, self.user)
        approve_structure(self.project_id, ApprovalRequest(document="treatment"), self.db, self.user)
        approve_structure(self.project_id, ApprovalRequest(document="outline"), self.db, self.user)

        script = get_screenplay(self.project_id, self.db, self.user)
        update_screenplay(
            self.project_id,
            ScreenplayUpdate(
                elements=[
                    {"id": "existing-heading", "type": "scene_heading", "text": "INT. OFFICE - DAY"},
                    {"id": "existing-action", "type": "action", "text": "Existing pages remain."},
                ],
            ),
            self.db,
            self.user,
        )
        with self.assertRaises(HTTPException) as confirmation:
            send_to_screenplay(self.project_id, SendToScreenplayRequest(), self.db, self.user)
        self.assertEqual(confirmation.exception.status_code, 409)

        sent = send_to_screenplay(
            self.project_id, SendToScreenplayRequest(append=True), self.db, self.user
        )
        self.assertEqual(sent["scene_count"], 1)
        script_after = get_screenplay(self.project_id, self.db, self.user)
        self.assertEqual(script_after["elements"][1]["text"], "Existing pages remain.")
        self.assertEqual(len(script_after["elements"]), 4)
