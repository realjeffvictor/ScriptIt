import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.preproduction import BreakdownAnalyzeInput, TeamInviteInput, analyse_breakdown, invite_team_member
from app.database.base import Base
from app.models.phase1 import User
from app.models.project import ProductionType, Project
from app.models.screenplay import Screenplay, ScreenplayVersion


class PreproductionAPITests(unittest.TestCase):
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
            self.user = User(name="Producer", email="producer@example.test", password_hash="test")
            db.add(self.user)
            db.flush()
            self.project = Project(
                owner_id=self.user.id,
                title="Production Test",
                production_type=ProductionType.FEATURE_FILM,
                genre="Drama",
                genres=["Drama"],
            )
            db.add(self.project)
            db.flush()
            self.user_id = self.user.id
            self.project_id = self.project.id
            self.screenplay = Screenplay(project_id=self.project.id, elements=[], title_page={}, settings={})
            db.add(self.screenplay)
            db.flush()
            self.version = ScreenplayVersion(
                screenplay_id=self.screenplay.id,
                elements=[
                    {"id": "s1", "type": "scene_heading", "text": "INT. HOUSE - DAY"},
                    {"id": "a1", "type": "action", "text": "Mina enters the kitchen."},
                    {"id": "c1", "type": "character", "text": "MINA"},
                    {"id": "d1", "type": "dialogue", "text": "I'm home."},
                ],
                title_page={},
                settings={},
                label="Version 1",
                source="manual",
                author_id=self.user.id,
            )
            db.add(self.version)
            db.commit()
            self.version_id = self.version.id

        self.user = self.db.get(User, self.user_id)

    def tearDown(self) -> None:
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_owner_can_invite_team_member(self) -> None:
        invitation = invite_team_member(
            self.project_id,
            TeamInviteInput(email="director@company.com", role="Director", message="Welcome aboard"),
            None,
            self.db,
            self.user,
        )
        self.assertEqual(invitation["email"], "director@company.com")
        self.assertEqual(invitation["role"], "Director")
        self.assertEqual(invitation["permissions"]["breakdown"], "approve")
        self.assertEqual(invitation["permissions"]["element_lists"], "edit")

    def test_owner_can_analyse_breakdown_for_version(self) -> None:
        result = analyse_breakdown(
            self.project_id,
            BreakdownAnalyzeInput(version_id=self.version_id),
            self.db,
            self.user,
        )
        self.assertEqual(result["scene_count"], 1)
        self.assertEqual(result["scenes"][0]["heading"], "INT. HOUSE - DAY")
        self.assertEqual(result["scenes"][0]["status"], "ai-suggested")


if __name__ == "__main__":
    unittest.main()
