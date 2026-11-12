import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.rewrites import (
    AnalyzeRequest,
    ApplyRecommendationRequest,
    RecommendationUpdate,
    analyze_rewrite_pass,
    apply_recommendation,
    update_recommendation,
)
from app.database.base import Base
from app.models.phase1 import StoryBibleVersion, User
from app.models.project import ProductionType, Project
from app.models.screenplay import RewriteReport, Screenplay, ScreenplayVersion


class FakeResponse:
    def __init__(self, value: dict) -> None:
        self.value = value

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def __iter__(self):
        return iter([])

    def read(self) -> bytes:
        return json.dumps(self.value).encode()


class RewriteAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.user = User(name="Writer", email="rewrite@example.test", password_hash="test")
        self.db.add(self.user)
        self.db.flush()
        self.project = Project(
            owner_id=self.user.id,
            title="Rewrite Test",
            production_type=ProductionType.FEATURE_FILM,
            genre="Drama",
            genres=["Drama"],
        )
        self.db.add(self.project)
        self.db.flush()
        self.screenplay = Screenplay(
            project_id=self.project.id,
            elements=[
                {"id": "heading-1", "type": "scene_heading", "text": "INT. ROOM - DAY"},
                {"id": "action-1", "type": "action", "text": "Mara opens the door."},
            ],
            title_page={"title": "Rewrite Test"},
            settings={},
        )
        self.db.add(self.screenplay)
        self.db.flush()
        self.first_draft = ScreenplayVersion(
            screenplay_id=self.screenplay.id,
            elements=self.screenplay.elements,
            title_page=self.screenplay.title_page,
            settings=self.screenplay.settings,
            label="First Draft",
            source="manual",
            author_id=self.user.id,
        )
        self.db.add(self.first_draft)
        self.db.add(StoryBibleVersion(
            project_id=self.project.id,
            version=1,
            snapshot={"sections": {"logline": "Mara opens a door."}, "characters": []},
        ))
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_analysis_is_saved_and_text_recommendation_requires_current_text(self) -> None:
        suggestion = {
            "summary": {
                "strengths": ["Clear visual start."],
                "main_concerns": ["The action is generic."],
                "priority_order": ["Clarify the emotional turn."],
                "running_summary": "Mara opens a door.",
            },
            "recommendations": [{
                "scene_number": 1,
                "target_element_id": "action-1",
                "original_passage": "Mara opens the door.",
                "category": "character",
                "issue": "Missed emotional beat",
                "explanation": "The approved arc establishes her fear of returning.",
                "suggested_alternative": "Mara hesitates, then opens the door.",
                "expected_improvement": "Makes the choice visible.",
                "severity": "should-fix",
                "recommendation_type": "text",
            }],
        }
        provider_response = {"choices": [{"message": {"content": json.dumps(suggestion)}}]}
        with patch.multiple(
            "app.core.config.settings",
            AI_API_KEY="test-key",
            AI_BASE_URL="https://provider.test/v1",
            AI_MODEL="test-model",
        ):
            with patch("app.api.v1.rewrites.urlopen", return_value=FakeResponse(provider_response)):
                report_data = analyze_rewrite_pass(
                    self.project.id, AnalyzeRequest(pass_name="Character"), self.db, self.user
                )

        self.assertEqual(report_data["status"], "complete")
        self.assertEqual(len(report_data["recommendations"]), 1)
        recommendation = report_data["recommendations"][0]
        self.assertTrue(recommendation["applyable"])
        original_elements = json.loads(json.dumps(self.screenplay.elements))
        updated = apply_recommendation(
            self.project.id,
            report_data["id"],
            recommendation["id"],
            ApplyRecommendationRequest(),
            self.db,
            self.user,
        )
        self.assertTrue(updated["applied"])
        self.db.refresh(self.screenplay)
        self.assertEqual(self.screenplay.elements[1]["text"], "Mara hesitates, then opens the door.")
        saved_snapshot = self.db.query(ScreenplayVersion).filter(
            ScreenplayVersion.label.like("Before applying rewrite recommendation:%")
        ).first()
        self.assertIsNotNone(saved_snapshot)
        self.assertEqual(saved_snapshot.elements, original_elements)

    def test_partial_chunk_results_are_saved_when_provider_fails(self) -> None:
        self.screenplay.elements = [
            *self.screenplay.elements,
            {"id": "heading-2", "type": "scene_heading", "text": "EXT. ROAD - NIGHT"},
            {"id": "action-long", "type": "action", "text": "A" * 13000},
            {"id": "heading-3", "type": "scene_heading", "text": "INT. CAR - NIGHT"},
            {"id": "action-next", "type": "action", "text": "The scene continues."},
        ]
        self.db.commit()
        chunk_result = {
            "summary": {
                "strengths": ["Strong opening."],
                "main_concerns": [],
                "priority_order": [],
                "running_summary": "Mara opens the scene.",
            },
            "recommendations": [],
        }
        provider_response = {"choices": [{"message": {"content": json.dumps(chunk_result)}}]}
        with patch.multiple(
            "app.core.config.settings",
            AI_API_KEY="test-key",
            AI_BASE_URL="https://provider.test/v1",
            AI_MODEL="test-model",
        ):
            with patch(
                "app.api.v1.rewrites.urlopen",
                side_effect=[FakeResponse(provider_response), TimeoutError()],
            ):
                report = analyze_rewrite_pass(
                    self.project.id, AnalyzeRequest(pass_name="Structure"), self.db, self.user
                )
        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["summary"]["chunks_completed"], 1)
        saved = self.db.query(RewriteReport).filter(RewriteReport.id == report["id"]).one()
        self.assertEqual(saved.status, "partial")

    def test_analysis_requires_first_draft_snapshot(self) -> None:
        self.db.query(ScreenplayVersion).filter(
            ScreenplayVersion.screenplay_id == self.screenplay.id,
        ).delete()
        self.db.commit()
        with self.assertRaises(HTTPException) as raised:
            analyze_rewrite_pass(
                self.project.id, AnalyzeRequest(pass_name="Structure"), self.db, self.user
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_rule_based_polish_works_without_ai(self) -> None:
        self.screenplay.elements = [
            self.screenplay.elements[0],
            {**self.screenplay.elements[1], "text": "x" * 170},
        ]
        self.db.commit()
        with patch("app.ai.provider.settings.AI_API_KEY", None):
            report = analyze_rewrite_pass(
                self.project.id, AnalyzeRequest(pass_name="Polish"), self.db, self.user
            )
        self.assertEqual(report["status"], "complete")
        self.assertTrue(report["summary"]["rule_based"])
        self.assertEqual(report["recommendations"][0]["issue"], "Overlong action line")

    def test_configured_polish_report_also_includes_rule_checks(self) -> None:
        self.screenplay.elements = [
            *self.screenplay.elements,
            {"id": "action-long", "type": "action", "text": "x" * 170},
        ]
        self.db.commit()
        provider_response = {"choices": [{"message": {"content": json.dumps({
            "summary": {
                "strengths": [],
                "main_concerns": [],
                "priority_order": [],
                "running_summary": "A short story.",
            },
            "recommendations": [],
        })}}]}
        with patch.multiple(
            "app.core.config.settings",
            AI_API_KEY="test-key",
            AI_BASE_URL="https://provider.test/v1",
            AI_MODEL="test-model",
        ):
            with patch("app.api.v1.rewrites.urlopen", return_value=FakeResponse(provider_response)):
                report = analyze_rewrite_pass(
                    self.project.id, AnalyzeRequest(pass_name="Polish"), self.db, self.user
                )
        self.assertTrue(report["summary"]["rule_based_checks"])
        self.assertTrue(any(item["issue"] == "Overlong action line" for item in report["recommendations"]))

    def test_structural_recommendation_can_be_dismissed_without_editing_script(self) -> None:
        report = RewriteReport(
            screenplay_id=self.screenplay.id,
            pass_name="Structure",
            status="complete",
            summary={},
            recommendations=[{
                "id": "rec-1",
                "recommendation_type": "structural",
                "applyable": False,
                "status": "pending",
                "issue": "Move the reveal earlier",
            }],
            source_version_id=self.first_draft.id,
            author_id=self.user.id,
        )
        self.db.add(report)
        self.db.commit()
        updated = update_recommendation(
            self.project.id,
            report.id,
            "rec-1",
            RecommendationUpdate(action="dismissed"),
            self.db,
            self.user,
        )
        self.assertEqual(updated["recommendations"][0]["status"], "dismissed")
        self.assertEqual(self.screenplay.elements[1]["text"], "Mara opens the door.")


if __name__ == "__main__":
    unittest.main()
