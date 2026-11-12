import json
import math
import re
import uuid
from copy import deepcopy
from difflib import SequenceMatcher
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.ai.provider import create_chat_request, missing_configuration_variable, response_text
from app.core.auth import CurrentUserDep, DbDep
from app.models.phase1 import ProjectNote, StoryBibleVersion
from app.models.project import Project, ProductionType
from app.models.screenplay import RewriteReport, RewriteTask, Screenplay, ScreenplayVersion
from app.models.structure import StructureWorkspace

router = APIRouter(prefix="/api/v1/projects/{project_id}/rewrites", tags=["rewrites"])

PassName = Literal["Structure", "Character", "Dialogue", "Polish"]
RecommendationAction = Literal["accepted", "dismissed", "fix-later"]

PASS_PROMPTS = {
    "Structure": (
        "Evaluate dramatic structure, pacing, act breaks, conflict, stakes, plot holes, scene relevance, "
        "climax and ending against the approved beat sheet. Identify beats that are missing or unclear."
    ),
    "Character": (
        "Evaluate major characters' motivations, arc progress, relationships, emotional credibility and "
        "distinct voices against the approved story bible. Identify unexplained motivation changes and "
        "characters who disappear or repeat the same function."
    ),
    "Dialogue": (
        "Evaluate natural speech, subtext, repetition, exposition, unnecessary conversations, emotional "
        "effectiveness, character voice, and period or setting mismatches. Do not invent translations or "
        "cultural details; flag uncertainty for writer confirmation."
    ),
    "Polish": (
        "Evaluate grammar, spelling, screenplay formatting, action clarity and length, transitions, page "
        "economy, dialogue readability, and target runtime."
    ),
}


class AnalyzeRequest(BaseModel):
    pass_name: PassName


class RecommendationUpdate(BaseModel):
    action: RecommendationAction


class ApplyRecommendationRequest(BaseModel):
    suggested_alternative: str | None = Field(default=None, max_length=20000)


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.owner_id == user.id,
    ).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _screenplay_and_first_draft(db: DbDep, project: Project, user: CurrentUserDep):
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    if screenplay is None or not any(
        element.get("text", "").strip() for element in screenplay.elements
    ):
        raise HTTPException(status_code=409, detail="Add screenplay content before starting Rewrites.")
    first_draft = db.query(ScreenplayVersion).filter(
        ScreenplayVersion.screenplay_id == screenplay.id,
        ScreenplayVersion.label.ilike("first draft"),
    ).order_by(ScreenplayVersion.created_at.asc(), ScreenplayVersion.id.asc()).first()
    if first_draft is None:
        raise HTTPException(
            status_code=409,
            detail="Mark the first draft complete in Rewrites before analysing a pass.",
        )
    return screenplay, first_draft


def _latest_bible(db: DbDep, project_id: int) -> StoryBibleVersion | None:
    return db.query(StoryBibleVersion).filter(
        StoryBibleVersion.project_id == project_id,
    ).order_by(StoryBibleVersion.version.desc(), StoryBibleVersion.id.desc()).first()


def _chunks(elements: list[dict[str, Any]], limit: int = 12000) -> list[list[dict[str, Any]]]:
    scene_groups: list[list[dict[str, Any]]] = []
    current_scene: list[dict[str, Any]] = []
    scene_number = 0
    for element in elements:
        if element.get("type") == "scene_heading" and current_scene:
            scene_groups.append(current_scene)
            current_scene = []
        if element.get("type") == "scene_heading":
            scene_number += 1
        current_scene.append({**element, "scene_number": scene_number or None})
    if current_scene:
        scene_groups.append(current_scene)

    chunks: list[list[dict[str, Any]]] = []
    current_chunk: list[dict[str, Any]] = []
    current_size = 0
    for scene in scene_groups:
        scene_size = sum(len(str(element.get("text", ""))) + 100 for element in scene)
        if current_chunk and current_size + scene_size > limit:
            chunks.append(current_chunk)
            current_chunk = []
            current_size = 0
        current_chunk.extend(scene)
        current_size += scene_size
    if current_chunk:
        chunks.append(current_chunk)
    return chunks


def _parse_ai_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="The AI rewrite report was not valid JSON. Retry the analysis.") from exc
    if not isinstance(value, dict):
        raise HTTPException(status_code=502, detail="The AI rewrite report had an unexpected format. Retry the analysis.")
    return value


def _rule_based_polish(
    screenplay: Screenplay,
    project: Project,
) -> dict[str, Any]:
    elements = screenplay.elements
    recommendations: list[dict[str, Any]] = []
    known_names: list[tuple[str, dict[str, Any], int | None]] = []
    current_speaker = False
    for index, element in enumerate(elements):
        text = element.get("text", "")
        element_type = element.get("type")
        scene_number = sum(
            1 for previous in elements[:index + 1] if previous.get("type") == "scene_heading"
        ) or None
        issue = None
        explanation = ""
        if element_type == "scene_heading":
            current_speaker = False
        elif element_type == "character":
            current_speaker = bool(text.strip())
            name = text.strip().upper()
            if name:
                close_match = next(
                    (
                        (candidate, candidate_element, candidate_scene)
                        for candidate, candidate_element, candidate_scene in known_names
                        if 0.88 <= SequenceMatcher(None, name, candidate).ratio() < 1
                    ),
                    None,
                )
                if close_match:
                    issue = "Possibly inconsistent character spelling"
                    explanation = (
                        f"This cue is similar to '{close_match[0]}'. Confirm whether they refer to the same character."
                    )
                known_names.append((name, element, scene_number))
        elif element_type == "dialogue" and text.strip() and not current_speaker:
            issue = "Dialogue without a character cue"
            explanation = "This dialogue element is not preceded by a character name in the screenplay structure."
        elif element_type == "action" and (
            len(text.splitlines()) > 4
            or max((len(line) for line in text.splitlines()), default=0) > 160
        ):
            issue = "Overlong action line"
            explanation = "Long action blocks can be harder to scan on the page; consider breaking the action into shorter visual units."
        if issue:
            recommendations.append({
                "id": str(uuid.uuid4()),
                "scene_number": scene_number,
                "target_element_id": element.get("id"),
                "original_passage": text,
                "category": "formatting",
                "issue": issue,
                "explanation": explanation,
                "suggested_alternative": "",
                "expected_improvement": "Improve screenplay readability and consistency.",
                "severity": "should-fix",
                "recommendation_type": "text",
                "applyable": False,
                "status": "pending",
            })
    estimated_lines = 0
    for element in elements:
        text = element.get("text", "")
        width = 35 if element.get("type") in {"dialogue", "parenthetical", "character"} else 60
        estimated_lines += sum(max(1, math.ceil(len(line) / width)) for line in text.splitlines())
        estimated_lines += 1
    page_count = max(1, math.ceil(estimated_lines / 54))
    duration_numbers = [int(value) for value in re.findall(r"\d+", project.expected_duration or "")]
    target_pages = None
    duration_text = (project.expected_duration or "").lower()
    if duration_numbers and ("min" in duration_text or "hour" in duration_text or "hr" in duration_text):
        target_pages = sum(duration_numbers) * (60 if "hour" in duration_text or "hr" in duration_text else 1)
        if ("hour" in duration_text or "hr" in duration_text) and "min" in duration_text and len(duration_numbers) > 1:
            target_pages = duration_numbers[0] * 60 + duration_numbers[1]
        if abs(page_count - target_pages) > max(5, target_pages * 0.1):
            recommendations.append({
                "id": str(uuid.uuid4()),
                "scene_number": None,
                "target_element_id": None,
                "original_passage": "",
                "category": "pacing",
                "issue": "Estimated page count differs from target duration",
                "explanation": (
                    f"The current screenplay is approximately {page_count} pages versus a target of "
                    f"about {target_pages} pages based on the entered duration."
                ),
                "suggested_alternative": "",
                "expected_improvement": "Bring the draft closer to its intended runtime.",
                "severity": "should-fix",
                "recommendation_type": "structural",
                "applyable": False,
                "status": "pending",
            })
    word_count = sum(len(element.get("text", "").split()) for element in elements)
    scene_count = sum(element.get("type") == "scene_heading" for element in elements)
    summary = {
        "strengths": ["Rule-based formatting checks completed without AI."],
        "main_concerns": [item["issue"] for item in recommendations],
        "priority_order": ["Review formatting flags in context."],
        "stats": {
            "scene_count": scene_count,
            "word_count": word_count,
            "estimated_pages": page_count,
            "target_pages": target_pages,
        },
        "rule_based": True,
    }
    return {"summary": summary, "recommendations": recommendations}


def _report_data(report: RewriteReport) -> dict[str, Any]:
    return {
        "id": report.id,
        "pass_name": report.pass_name,
        "status": report.status,
        "summary": report.summary,
        "recommendations": report.recommendations,
        "source_version_id": report.source_version_id,
        "created_at": report.created_at,
    }


@router.get("/reports")
def list_reports(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    if screenplay is None:
        return []
    reports = db.query(RewriteReport).filter(
        RewriteReport.screenplay_id == screenplay.id,
    ).order_by(RewriteReport.created_at.desc(), RewriteReport.id.desc()).limit(100).all()
    return [_report_data(report) for report in reports]


@router.get("/tasks")
def list_rewrite_tasks(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    if screenplay is None:
        return []
    tasks = db.query(RewriteTask).join(
        RewriteReport, RewriteTask.report_id == RewriteReport.id,
    ).filter(
        RewriteReport.screenplay_id == screenplay.id,
    ).order_by(RewriteTask.created_at.desc(), RewriteTask.id.desc()).limit(200).all()
    return [{
        "id": task.id,
        "report_id": task.report_id,
        "recommendation_id": task.recommendation_id,
        "scene_number": task.scene_number,
        "description": task.description,
        "status": task.status,
        "created_at": task.created_at,
    } for task in tasks]


@router.post("/analyze")
def analyze_rewrite_pass(
    project_id: int,
    body: AnalyzeRequest,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    screenplay, first_draft = _screenplay_and_first_draft(db, project, user)
    workspace = db.query(StructureWorkspace).filter(
        StructureWorkspace.project_id == project.id,
    ).first()
    bible = _latest_bible(db, project.id)
    polish_checks = _rule_based_polish(screenplay, project) if body.pass_name == "Polish" else None
    if polish_checks and missing_configuration_variable():
        report = RewriteReport(
            screenplay_id=screenplay.id,
            pass_name="Polish",
            status="complete",
            summary=polish_checks["summary"],
            recommendations=polish_checks["recommendations"],
            source_version_id=first_draft.id,
            author_id=user.id,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return _report_data(report)

    chunks = _chunks(screenplay.elements)
    if not chunks:
        raise HTTPException(status_code=409, detail="The screenplay has no content to analyse.")

    report = RewriteReport(
        screenplay_id=screenplay.id,
        pass_name=body.pass_name,
        status="in-progress",
        summary={"strengths": [], "main_concerns": [], "priority_order": [], "running_summary": ""},
        recommendations=[],
        source_version_id=first_draft.id,
        author_id=user.id,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    notes = [
        item.note[:2000] for item in reversed(
            db.query(ProjectNote).filter(
                ProjectNote.project_id == project.id,
            ).order_by(ProjectNote.created_at.desc()).limit(20).all()
        )
    ]
    context = {
        "project": {
            "title": project.title,
            "production_type": project.production_type.value,
            "genres": project.genres or [project.genre],
            "duration": project.expected_duration,
            "setting": project.setting,
            "period": project.historical_period,
            "language": project.language,
            "country": project.country,
            "region": project.region,
            "community": project.community,
            "production_scale": project.production_scale,
        },
        "approved_story_bible": bible.snapshot if bible else None,
        "approved_structure": {
            "beat_sheet": workspace.beats if workspace and workspace.beat_status == "approved" else None,
            "treatment": workspace.treatment if workspace and workspace.treatment_status == "approved" else None,
            "outline": workspace.scenes if workspace and workspace.outline_status == "approved" else None,
        },
        "writer_notes": notes,
    }
    if project.production_type == ProductionType.DOCUMENTARY:
        rules = (
            "Documentary rewrite review only. Never invent or rewrite facts, quotations, source references, "
            "or interview answers. Identify material as Confirmed, Interview Material, Proposed Narration, "
            "or Needs Verification. Flag claims that lack confirmation."
        )
    else:
        rules = (
            "Use approved documents as canon. Do not invent characters, cultural facts, translations, or "
            "period technology. Every suggestion is unapplied. Recommendations must quote exact source text "
            "from a single supplied element when text-level, return its element_id, and keep replacement text "
            "for that element only. Structural suggestions must be marked recommendation_type='structural' "
            "and must not pretend to be directly applicable."
        )
    running_summary = ""
    all_recommendations: list[dict[str, Any]] = []
    combined_summary: dict[str, Any] = {"strengths": [], "main_concerns": [], "priority_order": []}
    for chunk_index, chunk in enumerate(chunks):
        prompt = {
            **context,
            "pass": body.pass_name,
            "pass_instructions": PASS_PROMPTS[body.pass_name],
            "whole_story_summary_so_far": running_summary,
            "chunk_index": chunk_index + 1,
            "chunk_count": len(chunks),
            "script_elements": chunk,
            "required_output": {
                "summary": {
                    "strengths": ["..."],
                    "main_concerns": ["..."],
                    "priority_order": ["..."],
                    "running_summary": "...",
                },
                "recommendations": [{
                    "scene_number": 1,
                    "target_element_id": "exact supplied element id or null",
                    "original_passage": "exact text from that element or empty for a structural recommendation",
                    "category": "structure|character|dialogue|continuity|formatting|period|other",
                    "issue": "short issue label",
                    "explanation": "specific reason grounded in supplied context",
                    "suggested_alternative": "replacement text or clear structural task",
                    "expected_improvement": "expected benefit",
                    "severity": "must-fix|should-fix|optional",
                    "recommendation_type": "text|structural",
                }],
            },
        }
        messages = [
            {
                "role": "system",
                "content": (
                    "You are ScriptForge's rewrite consultant. The writer owns the script and makes every "
                    "decision. Return a report only, never claim to apply changes. Restrict conclusions to "
                    "provided context; identify uncertainty. Return valid JSON only. "
                    f"{rules} Required pass: {PASS_PROMPTS[body.pass_name]}"
                ),
            },
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ]
        try:
            request = create_chat_request(messages, stream=False, temperature=0.3)
            with urlopen(request, timeout=90) as response:
                result = _parse_ai_json(response_text(json.load(response)))
            chunk_summary = result.get("summary", {})
            if isinstance(chunk_summary, dict):
                for key in ("strengths", "main_concerns", "priority_order"):
                    values = chunk_summary.get(key, [])
                    if isinstance(values, list):
                        combined_summary[key].extend(value for value in values if isinstance(value, str))
                next_summary = chunk_summary.get("running_summary")
                if isinstance(next_summary, str):
                    running_summary = next_summary[:8000]
            suggestions = result.get("recommendations", [])
            if not isinstance(suggestions, list):
                raise HTTPException(status_code=502, detail="The AI report has an invalid recommendations list.")
            known_elements = {element.get("id"): element for element in chunk}
            for suggestion in suggestions:
                if not isinstance(suggestion, dict):
                    continue
                target_id = suggestion.get("target_element_id")
                if not isinstance(target_id, str):
                    target_id = None
                element = known_elements.get(target_id)
                scene_number = suggestion.get("scene_number")
                if not isinstance(scene_number, int) or scene_number < 1:
                    scene_number = None
                original = suggestion.get("original_passage")
                replacement = suggestion.get("suggested_alternative")
                if not isinstance(original, str):
                    original = ""
                if not isinstance(replacement, str):
                    replacement = ""
                recommendation_type = suggestion.get("recommendation_type")
                is_text = recommendation_type == "text"
                applyable = bool(
                    is_text and element and original and replacement
                    and original in str(element.get("text", ""))
                )
                all_recommendations.append({
                    "id": str(uuid.uuid4()),
                    "scene_number": scene_number,
                    "target_element_id": target_id if element else None,
                    "original_passage": original,
                    "category": str(suggestion.get("category", "other"))[:60],
                    "issue": str(suggestion.get("issue", "Review suggestion"))[:300],
                    "explanation": str(suggestion.get("explanation", ""))[:4000],
                    "suggested_alternative": replacement[:20000],
                    "expected_improvement": str(suggestion.get("expected_improvement", ""))[:2000],
                    "severity": suggestion.get("severity")
                    if suggestion.get("severity") in {"must-fix", "should-fix", "optional"} else "optional",
                    "recommendation_type": "text" if is_text else "structural",
                    "applyable": applyable,
                    "status": "pending",
                })
            report.summary = {
                **combined_summary,
                "running_summary": running_summary,
                "chunks_completed": chunk_index + 1,
                "chunks_total": len(chunks),
                "rule_based": False,
            }
            report.recommendations = list(all_recommendations)
            report.status = "in-progress" if chunk_index + 1 < len(chunks) else "complete"
            db.commit()
        except HTTPException as exc:
            if exc.status_code == 503 and chunk_index == 0:
                db.delete(report)
                db.commit()
                raise
            report.summary = {
                **combined_summary,
                "running_summary": running_summary,
                "chunks_completed": chunk_index,
                "chunks_total": len(chunks),
                "partial_error": exc.detail,
            }
            report.recommendations = list(all_recommendations)
            report.status = "partial"
            db.commit()
            break
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            report.summary = {
                **combined_summary,
                "running_summary": running_summary,
                "chunks_completed": chunk_index,
                "chunks_total": len(chunks),
                "partial_error": "AI analysis stopped during a chunk. Retry to complete the report.",
            }
            report.recommendations = list(all_recommendations)
            report.status = "partial"
            db.commit()
            break
    if polish_checks:
        report.recommendations = [
            *polish_checks["recommendations"],
            *report.recommendations,
        ]
        summary = dict(report.summary)
        summary["stats"] = polish_checks["summary"]["stats"]
        summary["rule_based_checks"] = True
        summary["strengths"] = [
            *polish_checks["summary"]["strengths"],
            *summary.get("strengths", []),
        ]
        summary["main_concerns"] = [
            *polish_checks["summary"]["main_concerns"],
            *summary.get("main_concerns", []),
        ]
        report.summary = summary
        db.commit()
    db.refresh(report)
    return _report_data(report)


@router.patch("/reports/{report_id}/recommendations/{recommendation_id}")
def update_recommendation(
    project_id: int,
    report_id: int,
    recommendation_id: str,
    body: RecommendationUpdate,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    report = db.query(RewriteReport).filter(
        RewriteReport.id == report_id,
        RewriteReport.screenplay_id == screenplay.id if screenplay else False,
    ).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Rewrite report not found.")
    recommendations = [dict(item) for item in report.recommendations]
    recommendation = next((item for item in recommendations if item.get("id") == recommendation_id), None)
    if recommendation is None:
        raise HTTPException(status_code=404, detail="Rewrite recommendation not found.")
    if body.action == "accepted" and recommendation.get("recommendation_type") == "text":
        raise HTTPException(
            status_code=409,
            detail="Text recommendations must be applied explicitly from the report.",
        )
    if body.action == "accepted" and recommendation.get("recommendation_type") == "structural":
        existing_task = db.query(RewriteTask).filter(
            RewriteTask.report_id == report.id,
            RewriteTask.recommendation_id == recommendation_id,
        ).first()
        if existing_task is None:
            db.add(RewriteTask(
                report_id=report.id,
                recommendation_id=recommendation_id,
                scene_number=recommendation.get("scene_number"),
                description=f"{recommendation.get('issue', 'Structural revision')}: "
                f"{recommendation.get('suggested_alternative', '')}",
                author_id=user.id,
            ))
    recommendation["status"] = body.action
    report.recommendations = recommendations
    db.commit()
    db.refresh(report)
    return _report_data(report)


@router.post("/reports/{report_id}/recommendations/{recommendation_id}/apply")
def apply_recommendation(
    project_id: int,
    report_id: int,
    recommendation_id: str,
    body: ApplyRecommendationRequest,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    if screenplay is None:
        raise HTTPException(status_code=404, detail="Screenplay not found.")
    report = db.query(RewriteReport).filter(
        RewriteReport.id == report_id,
        RewriteReport.screenplay_id == screenplay.id,
    ).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Rewrite report not found.")
    recommendations = [dict(item) for item in report.recommendations]
    recommendation = next((item for item in recommendations if item.get("id") == recommendation_id), None)
    if recommendation is None:
        raise HTTPException(status_code=404, detail="Rewrite recommendation not found.")
    if recommendation.get("status") != "pending" or not recommendation.get("applyable"):
        raise HTTPException(status_code=409, detail="This recommendation is not available for direct application.")
    element = next(
        (item for item in screenplay.elements if item.get("id") == recommendation.get("target_element_id")),
        None,
    )
    original = recommendation.get("original_passage", "")
    replacement = (
        body.suggested_alternative
        if body.suggested_alternative is not None
        else recommendation.get("suggested_alternative", "")
    )
    if element is None or not original or original not in element.get("text", ""):
        raise HTTPException(
            status_code=409,
            detail="The screenplay text has changed since this report. Re-analyse before applying this recommendation.",
        )
    version = ScreenplayVersion(
        screenplay_id=screenplay.id,
        elements=deepcopy(screenplay.elements),
        title_page=screenplay.title_page,
        settings=screenplay.settings,
        label=f"Before applying rewrite recommendation: {recommendation['issue'][:120]}",
        source="manual",
        author_id=user.id,
    )
    db.add(version)
    updated_elements = deepcopy(screenplay.elements)
    target = next(item for item in updated_elements if item.get("id") == recommendation.get("target_element_id"))
    target["text"] = target["text"].replace(original, replacement, 1)
    screenplay.elements = updated_elements
    recommendation["status"] = "accepted"
    recommendation["applied"] = True
    recommendation["suggested_alternative"] = replacement
    report.recommendations = recommendations
    db.commit()
    return {"applied": True, "snapshot_id": version.id, "recommendation_id": recommendation_id}
