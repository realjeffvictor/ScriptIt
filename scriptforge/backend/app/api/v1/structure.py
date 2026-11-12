import json
import uuid
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.ai.provider import create_chat_request, response_text
from app.core.auth import CurrentUserDep, DbDep
from app.models.phase1 import StoryBibleVersion
from app.models.project import Character, Project, ProductionType
from app.models.screenplay import Screenplay, ScreenplayVersion
from app.models.structure import StructureVersion, StructureWorkspace

router = APIRouter(prefix="/api/v1/projects/{project_id}/structure", tags=["structure"])

FRAMEWORKS = {
    "three-act": [
        "Opening Image", "Protagonist Introduced", "World Established", "Inciting Incident",
        "First Act Break", "Rising Conflict", "Complications", "Midpoint", "Escalation",
        "All Is Lost", "Dark Night of the Soul", "Second Act Break", "Climax",
        "Final Confrontation", "Resolution", "Final Image",
    ],
    "save-the-cat": [
        "Opening Image", "Theme Stated", "Set-Up", "Catalyst", "Debate", "Break into Two",
        "B Story", "Fun and Games", "Midpoint", "Bad Guys Close In", "All Is Lost",
        "Dark Night of the Soul", "Break into Three", "Finale", "Final Image",
    ],
    "hero-journey": [
        "Ordinary World", "Call to Adventure", "Refusal", "Meeting the Mentor", "Crossing the Threshold",
        "Tests and Allies", "Approach", "Ordeal", "Reward", "Road Back", "Resurrection", "Return with Elixir",
    ],
    "sequence": [
        "Opening", "Sequence One", "Sequence Two", "Sequence Three", "Sequence Four",
        "Sequence Five", "Sequence Six", "Sequence Seven", "Sequence Eight", "Resolution",
    ],
    "five-act": [
        "Exposition", "Rising Action", "Climax", "Falling Action", "Denouement",
    ],
    "freytag": [
        "Exposition", "Inciting Incident", "Rising Action", "Climax", "Falling Action", "Catastrophe",
    ],
    "nonlinear": ["Opening", "Movement One", "Movement Two", "Movement Three", "Convergence", "Resolution"],
}

FRAMEWORK_INFO = {
    "three-act": ("Three-Act Structure", "A flexible setup, confrontation, and resolution arc."),
    "save-the-cat": ("Save the Cat", "A beat-driven commercial structure with clear turning points."),
    "hero-journey": ("Hero's Journey", "A transformation arc through departure, initiation, and return."),
    "sequence": ("Sequence Approach", "A chain of manageable dramatic sequences with their own turns."),
    "five-act": ("Five-Act Structure", "A rising dramatic arc across five movements."),
    "freytag": ("Freytag's Pyramid", "A classical arc of exposition, rising action, climax, and falling action."),
    "nonlinear": ("Nonlinear/custom", "A flexible framework for braided, episodic, or experimental narratives."),
}


class WorkspaceUpdate(BaseModel):
    changes: dict[str, Any] = Field(max_length=100)


class ApprovalRequest(BaseModel):
    document: Literal["beat-sheet", "treatment", "outline", "season", "episode"]
    override_gate: bool = False


class GenerateRequest(BaseModel):
    kind: Literal["beats", "treatments", "scenes", "season", "documentary", "analysis", "recommendation"]
    episode_id: str | None = None


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == user.id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _latest_bible(db: DbDep, project_id: int) -> StoryBibleVersion | None:
    return (
        db.query(StoryBibleVersion)
        .filter(StoryBibleVersion.project_id == project_id)
        .order_by(StoryBibleVersion.version.desc(), StoryBibleVersion.id.desc())
        .first()
    )


def _workspace(db: DbDep, project: Project, user: CurrentUserDep) -> StructureWorkspace:
    bible = _latest_bible(db, project.id)
    if bible is None:
        raise HTTPException(status_code=409, detail="Approve a Story Bible in Stage One before using Structure.")
    workspace = db.query(StructureWorkspace).filter(StructureWorkspace.project_id == project.id).first()
    if workspace is None:
        workspace = StructureWorkspace(project_id=project.id, bible_version_id=bible.id)
        db.add(workspace)
        db.flush()
    elif workspace.bible_version_id != bible.id:
        message = f"Story Bible version {bible.version} is newer than the approved structure reference."
        if not any(flag.get("description") == message and flag.get("status") != "dismissed"
                   for flag in workspace.consistency_flags):
            workspace.consistency_flags = [*workspace.consistency_flags, {
                "id": str(uuid.uuid4()),
                "source_document": "story-bible",
                "dependent_document": "stage-two",
                "description": message,
                "status": "needs-review",
            }][-100:]
    return workspace


def _snapshot(workspace: StructureWorkspace) -> dict[str, Any]:
    return {
        "bible_version_id": workspace.bible_version_id,
        "document_bible_versions": workspace.document_bible_versions,
        "framework": workspace.framework,
        "beats": workspace.beats,
        "beat_alternatives": workspace.beat_alternatives,
        "beat_status": workspace.beat_status,
        "treatment": workspace.treatment,
        "treatment_alternatives": workspace.treatment_alternatives,
        "treatment_status": workspace.treatment_status,
        "scenes": workspace.scenes,
        "outline_status": workspace.outline_status,
        "seasons": workspace.seasons,
        "episodes": workspace.episodes,
        "selected_episode_id": workspace.selected_episode_id,
        "documentary_items": workspace.documentary_items,
        "consistency_flags": workspace.consistency_flags,
    }


def _response(db: DbDep, project: Project, workspace: StructureWorkspace) -> dict[str, Any]:
    bible = _latest_bible(db, project.id)
    characters = (
        db.query(Character).filter(Character.project_id == project.id).order_by(Character.id.asc()).all()
    )
    review_documents = []
    for document, document_status in (
        ("beat-sheet", workspace.beat_status),
        ("treatment", workspace.treatment_status),
        ("outline", workspace.outline_status),
    ):
        if bible and document_status == "approved" and workspace.document_bible_versions.get(document) != bible.id:
            review_documents.append(document)
    if workspace.beat_status == "in-progress":
        review_documents.extend(["beat-sheet", "treatment", "outline"])
    elif workspace.treatment_status == "in-progress":
        review_documents.extend(["treatment", "outline"])
    elif workspace.outline_status == "in-progress":
        review_documents.append("outline")

    return {
        **_snapshot(workspace),
        "project_id": project.id,
        "production_type": project.production_type.value,
        "project": {
            "title": project.title,
            "genre": project.genre,
            "genres": project.genres or [],
            "duration": project.expected_duration,
            "setting": project.setting,
            "period": project.historical_period,
            "production_scale": project.production_scale,
        },
        "characters": [{"id": item.id, "name": item.name, "role": item.role} for item in characters],
        "bible_approved": bible is not None,
        "bible_version": bible.version if bible else None,
        "needs_review_documents": list(dict.fromkeys(review_documents)),
        "needs_review": bool(review_documents)
        or bool(
            bible and any(
                document_status == "approved" and workspace.document_bible_versions.get(document) != bible.id
                for document, document_status in (
                    ("beat-sheet", workspace.beat_status),
                    ("treatment", workspace.treatment_status),
                    ("outline", workspace.outline_status),
                )
            )
        ),
        "progress": {
            "beat-sheet": workspace.beat_status,
            "treatment": workspace.treatment_status,
            "outline": workspace.outline_status,
        },
        "frameworks": [
            {"id": key, "name": name, "description": description}
            for key, (name, description) in FRAMEWORK_INFO.items()
        ],
    }


@router.get("")
def get_structure(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    bible = _latest_bible(db, project.id)
    if bible is None:
        return {
            "project_id": project.id,
            "production_type": project.production_type.value,
            "bible_approved": False,
            "bible_version": None,
            "project": {"title": project.title},
        }
    workspace = _workspace(db, project, user)
    db.commit()
    return _response(db, project, workspace)


@router.put("")
def update_structure(project_id: int, body: WorkspaceUpdate, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    workspace = _workspace(db, project, user)
    allowed = {
        "framework", "beats", "beat_alternatives", "treatment", "treatment_alternatives",
        "scenes", "seasons", "episodes", "selected_episode_id", "documentary_items",
        "consistency_flags",
    }
    unknown = set(body.changes) - allowed
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unsupported Structure fields: {', '.join(sorted(unknown))}.")
    if project.production_type == ProductionType.TELEVISION_SERIES:
        proposed_episodes = body.changes.get("episodes")
        if proposed_episodes and not any(season.get("status") == "approved" for season in workspace.seasons):
            raise HTTPException(status_code=409, detail="Approve a season structure before adding episodes.")
        selected_episode = body.changes.get("selected_episode_id")
        if selected_episode and not any(episode.get("id") == selected_episode for episode in body.changes.get("episodes", workspace.episodes)):
            raise HTTPException(status_code=422, detail="Select an episode that belongs to this project.")
    changed_fields = {
        key for key, value in body.changes.items() if getattr(workspace, key) != value
    }
    for key, value in body.changes.items():
        if key == "framework" and value not in FRAMEWORKS:
            raise HTTPException(status_code=422, detail="Choose a supported story framework.")
        if key.endswith("alternatives") or key in {"beats", "scenes", "seasons", "episodes", "documentary_items", "consistency_flags"}:
            if not isinstance(value, list):
                raise HTTPException(status_code=422, detail=f"{key} must be a list.")
        setattr(workspace, key, value)
    if {"framework", "beats"} & changed_fields:
        workspace.beat_status = "in-progress"
        if workspace.treatment_status == "approved":
            workspace.treatment_status = "in-progress"
        if workspace.outline_status == "approved":
            workspace.outline_status = "in-progress"
    elif "treatment" in changed_fields:
        workspace.treatment_status = "in-progress"
        if workspace.outline_status == "approved":
            workspace.outline_status = "in-progress"
    elif "scenes" in changed_fields:
        workspace.outline_status = "in-progress"
    db.commit()
    db.refresh(workspace)
    return _response(db, project, workspace)


@router.post("/approve")
def approve_structure(project_id: int, body: ApprovalRequest, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    workspace = _workspace(db, project, user)
    if body.document == "beat-sheet" and not workspace.beats:
        raise HTTPException(status_code=409, detail="Add at least one beat before approving the beat sheet.")
    if body.document == "treatment" and workspace.beat_status != "approved":
        raise HTTPException(status_code=409, detail="Approve the beat sheet before approving the treatment.")
    if body.document == "treatment" and not workspace.treatment.strip():
        raise HTTPException(status_code=409, detail="Write a treatment before approving it.")
    if body.document == "outline" and (
        workspace.beat_status != "approved" or workspace.treatment_status != "approved"
    ) and not body.override_gate:
        raise HTTPException(status_code=409, detail="Approve the beat sheet and treatment, or explicitly override this gate.")
    if body.document == "outline" and not workspace.scenes:
        raise HTTPException(status_code=409, detail="Add at least one scene before approving the outline.")
    if body.document == "episode":
        if project.production_type == ProductionType.TELEVISION_SERIES:
            episodes = workspace.episodes
            current_index = next(
                (index for index, item in enumerate(episodes) if item.get("id") == workspace.selected_episode_id),
                None,
            )
            if current_index is not None and any(
                item.get("status") != "structure-complete" for item in episodes[:current_index]
            ):
                raise HTTPException(status_code=409, detail="Complete the earlier episode before advancing.")
        episode = next(
            (item for item in workspace.episodes if item.get("id") == workspace.selected_episode_id),
            None,
        )
        if episode is None:
            raise HTTPException(status_code=409, detail="Select an episode to complete its structure.")
        if not episode.get("logline"):
            raise HTTPException(status_code=409, detail="Add an episode logline before marking its structure complete.")
        episode["status"] = "structure-complete"
        workspace.episodes = list(workspace.episodes)
    elif body.document == "season":
        if not workspace.seasons:
            raise HTTPException(status_code=409, detail="Add at least one season before approving the series structure.")
        for season in workspace.seasons:
            season["status"] = "approved"
        workspace.seasons = list(workspace.seasons)
    else:
        status_field = {
            "beat-sheet": "beat_status",
            "treatment": "treatment_status",
            "outline": "outline_status",
        }[body.document]
        setattr(workspace, status_field, "approved")
    bible = _latest_bible(db, project.id)
    if bible:
        document_versions = dict(workspace.document_bible_versions)
        document_versions[body.document] = bible.id
        workspace.document_bible_versions = document_versions
    version = StructureVersion(
        workspace_id=workspace.id,
        document_type=body.document,
        snapshot=_snapshot(workspace),
        label=f"Approved {body.document}",
        author_id=user.id,
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return {"version_id": version.id, "document": version.document_type, "created_at": version.created_at}


@router.get("/versions")
def list_structure_versions(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    if _latest_bible(db, project.id) is None:
        return []
    workspace = (
        db.query(StructureWorkspace)
        .filter(StructureWorkspace.project_id == project.id)
        .first()
    )
    if workspace is None:
        return []
    versions = (
        db.query(StructureVersion)
        .filter(StructureVersion.workspace_id == workspace.id)
        .order_by(StructureVersion.created_at.desc(), StructureVersion.id.desc())
        .limit(100)
        .all()
    )
    return [
        {"id": item.id, "document_type": item.document_type, "label": item.label, "snapshot": item.snapshot,
         "created_at": item.created_at}
        for item in versions
    ]


@router.post("/versions/{version_id}/restore")
def restore_structure_version(project_id: int, version_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    workspace = _workspace(db, project, user)
    version = db.query(StructureVersion).filter(
        StructureVersion.id == version_id, StructureVersion.workspace_id == workspace.id
    ).first()
    if version is None:
        raise HTTPException(status_code=404, detail="Structure version not found.")
    snapshot = version.snapshot
    fields = {
        "beat-sheet": ("framework", "beats", "beat_alternatives", "beat_status"),
        "treatment": ("treatment", "treatment_alternatives", "treatment_status"),
        "outline": ("scenes", "outline_status"),
        "season": ("seasons",),
        "episode": ("episodes", "selected_episode_id"),
    }.get(version.document_type, ())
    for key in fields:
        value = snapshot.get(key)
        setattr(workspace, key, value)
    if version.document_type in snapshot.get("document_bible_versions", {}):
        versions = dict(workspace.document_bible_versions)
        versions[version.document_type] = snapshot["document_bible_versions"][version.document_type]
        workspace.document_bible_versions = versions
    if version.document_type == "beat-sheet":
        workspace.treatment_status = "in-progress" if workspace.treatment_status == "approved" else workspace.treatment_status
        workspace.outline_status = "in-progress" if workspace.outline_status == "approved" else workspace.outline_status
    elif version.document_type == "treatment" and workspace.outline_status == "approved":
        workspace.outline_status = "in-progress"
    db.add(StructureVersion(
        workspace_id=workspace.id,
        document_type=version.document_type,
        snapshot=_snapshot(workspace),
        label=f"Restored from: {version.label}",
        author_id=user.id,
    ))
    db.commit()
    return {"restored_version_id": version.id}


def _parse_ai_json(text: str) -> Any:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="The AI response was not valid structured JSON. Please retry.") from exc


@router.post("/generate")
def generate_structure(project_id: int, body: GenerateRequest, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    workspace = _workspace(db, project, user)
    bible = _latest_bible(db, project.id)
    if bible is None:
        raise HTTPException(status_code=409, detail="Approve a Story Bible before requesting Structure suggestions.")
    if body.kind == "scenes" and project.production_type != ProductionType.DOCUMENTARY:
        selected_episode = body.episode_id or workspace.selected_episode_id
        if project.production_type == ProductionType.TELEVISION_SERIES and not selected_episode:
            raise HTTPException(status_code=409, detail="Select one episode before requesting its scene outline.")
        if project.production_type != ProductionType.TELEVISION_SERIES and (
            workspace.beat_status != "approved" or workspace.treatment_status != "approved"
        ):
            raise HTTPException(status_code=409, detail="Approve the beat sheet and treatment before suggesting scenes.")
    payload = {
        "request": body.kind,
        "production_type": project.production_type.value,
        "project": {
            "title": project.title, "genre": project.genre, "genres": project.genres,
            "duration": project.expected_duration, "setting": project.setting,
            "period": project.historical_period, "scale": project.production_scale,
        },
        "approved_story_bible": bible.snapshot,
        "characters": [
            {"name": item.name, "role": item.role, "goal": item.goal, "arc": item.arc}
            for item in db.query(Character).filter(Character.project_id == project.id).all()
        ],
        "current_framework": workspace.framework,
        "approved_beat_sheet": workspace.beats if workspace.beat_status == "approved" else None,
        "beat_sheet_alternatives": workspace.beat_alternatives if body.kind == "treatments" else None,
        "approved_treatment": workspace.treatment if workspace.treatment_status == "approved" else None,
        "approved_outline": workspace.scenes if workspace.outline_status == "approved" else None,
        "seasons": workspace.seasons,
        "episodes": workspace.episodes,
        "selected_episode_id": body.episode_id or workspace.selected_episode_id,
        "documentary_items": workspace.documentary_items,
    }
    db.commit()
    if project.production_type == ProductionType.DOCUMENTARY:
        rules = (
            "Documentary mode only. Never invent facts, quotations, source references, interview answers, "
            "or events. Label all items Confirmed, Interview Material, Proposed Narration, or Needs Verification. "
            "Explicitly return research gaps."
        )
    else:
        rules = (
            "Use only the approved story bible as canon. Generate exactly three distinct dramatic alternatives "
            "for beats and treatments; each must make a different structural or emotional choice and name its trade-off. "
            "When generating treatments, pair each with the beat sheet alternative at the same zero-based beat_index. "
            "Generate a single concise recommendation when asked for recommendation. For short films, scale beats and scenes "
            "to the runtime and avoid feature-length scene counts; aim for roughly one scene per 1.5-3 minutes."
        )
    schema = {
        "beats": '{"alternatives":[{"direction":"...","tradeoff":"...","beats":[{"id":"...","title":"...","description":"...","act":"...","start_page":1,"end_page":4}]}]}',
        "treatments": '{"alternatives":[{"beat_index":0,"direction":"...","tradeoff":"...","text":"..."}]}',
        "scenes": '{"scenes":[{"id":"...","heading":"INT./EXT.","location":"...","time":"...","characters":[],"what_happens":"...","objective":"...","conflict":"...","emotional_development":"...","information_revealed":"...","story_change":"...","connection_next":"...","beat_id":null,"status":"idea"}]}',
        "season": '{"seasons":[{"number":1,"theme":"...","logline":"...","synopsis":"...","central_conflict":"...","character_developments":"...","opening":"...","turning_points":[],"finale":"...","next_season_link":"...","episodes":[]}]}',
        "documentary": '{"items":[{"type":"chapter|research|interview|evidence|archive|location|narration|sequence","title":"...","description":"...","status":"Confirmed|Interview Material|Proposed Narration|Needs Verification","source_reference":"","footage_required":""}]}',
        "analysis": '{"flags":[{"type":"...","description":"...","status":"open"}]}',
        "recommendation": '{"framework":"...","reasoning":"..."}',
    }[body.kind]
    messages = [
        {
            "role": "system",
            "content": (
                "You are a Story Structure Consultant for ScriptForge. The writer is the sole creative authority. "
                "All output is an unapproved suggestion; never claim it has been applied. Respect genre, duration, "
                "setting, period, culture, scale, and approved canon. TV is a series of seasons and episodes, not a feature. "
                f"{rules} Return only valid JSON matching this schema: {schema}"
            ),
        },
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
    try:
        request = create_chat_request(messages, stream=False, temperature=0.7)
        with urlopen(request, timeout=90) as response:
            result = _parse_ai_json(response_text(json.load(response)))
    except HTTPException:
        raise
    except HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"The AI provider returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="The AI request failed. Check provider settings and retry.") from exc
    if body.kind in {"beats", "treatments"}:
        alternatives = result.get("alternatives") if isinstance(result, dict) else None
        if not isinstance(alternatives, list) or len(alternatives) < 3:
            raise HTTPException(status_code=502, detail="The AI returned fewer than three alternatives. Please retry.")
        result["alternatives"] = alternatives[:3]
    if project.production_type == ProductionType.DOCUMENTARY and body.kind == "documentary":
        items = result.get("items") if isinstance(result, dict) else None
        if not isinstance(items, list):
            raise HTTPException(status_code=502, detail="The documentary suggestion did not contain an item list.")
        for item in items:
            if not isinstance(item, dict):
                continue
            item["status"] = (
                "Proposed Narration" if item.get("type") == "narration"
                else "Interview Material" if item.get("type") == "interview"
                else "Needs Verification"
            )
            item["source_reference"] = ""
    return {"suggestion": True, "kind": body.kind, "result": result}


class SendToScreenplayRequest(BaseModel):
    append: bool = False


@router.post("/send-to-screenplay")
def send_to_screenplay(
    project_id: int, body: SendToScreenplayRequest, db: DbDep, user: CurrentUserDep
):
    project = _owned_project(db, project_id, user)
    if project.production_type == ProductionType.TELEVISION_SERIES:
        raise HTTPException(status_code=409, detail="Select an episode screenplay before sending an episode outline.")
    workspace = _workspace(db, project, user)
    if workspace.outline_status != "approved":
        raise HTTPException(status_code=409, detail="Approve the scene outline before sending it to the screenplay.")
    scenes = workspace.scenes
    if not scenes:
        raise HTTPException(status_code=409, detail="The approved outline has no scenes.")
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    if screenplay is None:
        screenplay = Screenplay(
            project_id=project.id,
            elements=[],
            title_page={"title": project.title},
            settings={"include_title_page": True, "show_contd": True},
        )
        db.add(screenplay)
        db.flush()
    nonempty = any(
        item.get("text", "").strip()
        and not (item.get("type") == "scene_heading" and item.get("text", "").strip() == "INT.")
        for item in screenplay.elements
    )
    if nonempty and not body.append:
        raise HTTPException(status_code=409, detail="The screenplay already contains text. Confirm append or cancel.")
    screenplay_version = ScreenplayVersion(
        screenplay_id=screenplay.id,
        elements=screenplay.elements,
        title_page=screenplay.title_page,
        settings=screenplay.settings,
        label="Before importing approved outline",
        source="manual",
        author_id=user.id,
    )
    db.add(screenplay_version)
    elements = list(screenplay.elements) if nonempty else []
    if elements and elements[-1].get("type") == "action" and not elements[-1].get("text", "").strip():
        elements.pop()
    for index, scene in enumerate(scenes, start=1):
        element_id = str(uuid.uuid4())
        heading = " ".join(
            part for part in (scene.get("heading", "INT."), scene.get("location", ""), scene.get("time", ""))
            if part
        ).strip().upper()
        action_placeholder = (
            scene.get("what_happens", "").strip().splitlines()[0][:500]
            if scene.get("what_happens", "").strip()
            else "[Scene action to be written.]"
        )
        elements.extend([
            {"id": element_id, "type": "scene_heading", "text": heading},
            {"id": str(uuid.uuid4()), "type": "action", "text": action_placeholder},
        ])
        scene["screenplay_element_id"] = element_id
        scene["scene_number"] = index
    screenplay.elements = elements
    workspace.scenes = list(scenes)
    db.commit()
    return {"element_count": len(elements), "scene_count": len(scenes), "screenplay_id": screenplay.id}
