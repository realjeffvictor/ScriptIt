from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.core.auth import CurrentUserDep, DbDep
from app.models.project import Project
from app.models.screenplay import Screenplay
from app.models.shooting_script import ScriptRevision
from app.models.storyboard import Shot, StoryboardFrame, StoryboardImage, StoryboardSettings
from app.services.image_gen import (
    MAX_UPLOAD_BYTES,
    MEDIA_TYPES,
    ImageGenerationError,
    build_prompt,
    delete_image_file,
    detect_image_type,
    generate_image,
    image_path,
    image_status,
    save_image,
)
from app.services.ai_shots import AIShotError, suggest_shots_with_ai
from app.services.shot_suggestions import suggest_shots

router = APIRouter(tags=["shot-list-and-storyboard"])
SL = "/api/v1/projects/{project_id}/shot-list"
SB = "/api/v1/projects/{project_id}/storyboard"
MAX_IMAGES_PER_FRAME = 12


# ---------- input models ----------
class ShotInput(BaseModel):
    scene_ref: str = Field(..., min_length=1, max_length=20)
    shot_size: str = Field(default="Medium Shot", max_length=40)
    camera_angle: str = Field(default="Eye level", max_length=60)
    camera_movement: str = Field(default="Static", max_length=60)
    subject: str = Field(default="", max_length=200)
    action: str = Field(default="", max_length=3000)
    composition: str = Field(default="", max_length=3000)
    lens: str = Field(default="", max_length=60)
    lighting: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(default=0, ge=0, le=3600)
    audio: str = Field(default="", max_length=2000)
    purpose: str = Field(default="", max_length=2000)
    notes: str = Field(default="", max_length=3000)
    status: Literal["proposed", "approved", "rejected"] = "proposed"


class ShotUpdate(BaseModel):
    shot_size: str | None = Field(default=None, max_length=40)
    camera_angle: str | None = Field(default=None, max_length=60)
    camera_movement: str | None = Field(default=None, max_length=60)
    subject: str | None = Field(default=None, max_length=200)
    action: str | None = Field(default=None, max_length=3000)
    composition: str | None = Field(default=None, max_length=3000)
    lens: str | None = Field(default=None, max_length=60)
    lighting: str | None = Field(default=None, max_length=2000)
    duration_seconds: int | None = Field(default=None, ge=0, le=3600)
    audio: str | None = Field(default=None, max_length=2000)
    purpose: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=3000)
    status: Literal["proposed", "approved", "rejected"] | None = None


class ShotOrderInput(BaseModel):
    scene_ref: str = Field(..., min_length=1, max_length=20)
    shot_ids: list[int]


class ShotSuggestInput(BaseModel):
    scene_ref: str = Field(..., min_length=1, max_length=20)
    replace: bool = False


class SettingsInput(BaseModel):
    look: Literal["sketch", "color"] | None = None
    style_notes: str | None = Field(default=None, max_length=4000)


class FrameInput(BaseModel):
    scene_ref: str = Field(default="", max_length=20)
    visual_description: str = Field(default="", max_length=3000)
    character_positioning: str = Field(default="", max_length=3000)
    camera_framing: str = Field(default="", max_length=200)
    environment: str = Field(default="", max_length=3000)
    lighting: str = Field(default="", max_length=2000)
    action: str = Field(default="", max_length=3000)
    audio_ref: str = Field(default="", max_length=2000)
    directors_note: str = Field(default="", max_length=3000)


class FrameUpdate(BaseModel):
    visual_description: str | None = Field(default=None, max_length=3000)
    character_positioning: str | None = Field(default=None, max_length=3000)
    camera_framing: str | None = Field(default=None, max_length=200)
    environment: str | None = Field(default=None, max_length=3000)
    lighting: str | None = Field(default=None, max_length=2000)
    action: str | None = Field(default=None, max_length=3000)
    audio_ref: str | None = Field(default=None, max_length=2000)
    directors_note: str | None = Field(default=None, max_length=3000)
    status: Literal["draft", "approved"] | None = None


class FrameOrderInput(BaseModel):
    frame_ids: list[int]


class GenerateInput(BaseModel):
    count: int = Field(default=1, ge=1, le=3)


# ---------- helpers ----------
def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == user.id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _script_scenes(db: DbDep, project_id: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str, bool]:
    revision = (
        db.query(ScriptRevision)
        .filter(ScriptRevision.project_id == project_id)
        .order_by(ScriptRevision.revision_number.desc())
        .first()
    )
    if revision is not None:
        elements = list(revision.elements or [])
        label = f"{revision.color} revision #{revision.revision_number}"
        locked = True
    else:
        screenplay = db.query(Screenplay).filter(Screenplay.project_id == project_id).first()
        elements = list(screenplay.elements) if screenplay else []
        label = "working script (not locked)"
        locked = False
    scenes: list[dict[str, Any]] = []
    count = 0
    for index, element in enumerate(elements):
        if element.get("type") != "scene_heading" or element.get("omitted"):
            continue
        count += 1
        scenes.append(
            {"ref": str(element.get("scene_number") or count), "heading": str(element.get("text") or ""), "index": index}
        )
    return scenes, elements, label, locked


def _scene_body(elements: list[dict[str, Any]], start: int) -> list[dict[str, Any]]:
    body: list[dict[str, Any]] = []
    for element in elements[start + 1:]:
        if element.get("type") == "scene_heading":
            break
        body.append(element)
    return body


def _next_number(db: DbDep, project_id: int, scene_ref: str) -> int:
    top = (
        db.query(func.max(Shot.shot_number))
        .filter(Shot.project_id == project_id, Shot.scene_ref == scene_ref)
        .scalar()
    )
    return (top or 0) + 1


SHOT_FIELDS = (
    "shot_size", "camera_angle", "camera_movement", "subject", "action", "composition",
    "lens", "lighting", "duration_seconds", "audio", "purpose", "notes", "status",
)


def _shot_dict(shot: Shot, known: set[str]) -> dict[str, Any]:
    data = {name: getattr(shot, name) for name in SHOT_FIELDS}
    data.update(
        {
            "id": shot.id,
            "scene_ref": shot.scene_ref,
            "scene_heading": shot.scene_heading,
            "shot_number": shot.shot_number,
            "source": shot.source,
            "scene_missing": shot.scene_ref not in known,
        }
    )
    return data


def _shot_payload(db: DbDep, project_id: int) -> dict[str, Any]:
    scenes, _elements, label, locked = _script_scenes(db, project_id)
    order = {scene["ref"]: i for i, scene in enumerate(scenes)}
    shots = db.query(Shot).filter(Shot.project_id == project_id).all()
    shots.sort(key=lambda s: (order.get(s.scene_ref, 10**6), s.shot_number, s.id))
    known = set(order)
    return {
        "scenes": [{"ref": s["ref"], "heading": s["heading"]} for s in scenes],
        "shots": [_shot_dict(s, known) for s in shots],
        "source_label": label,
        "locked": locked,
    }


def _shot_or_404(db: DbDep, project_id: int, shot_id: int) -> Shot:
    shot = db.query(Shot).filter(Shot.id == shot_id, Shot.project_id == project_id).first()
    if shot is None:
        raise HTTPException(status_code=404, detail="Shot not found.")
    return shot


def _delete_shot(db: DbDep, shot: Shot) -> None:
    db.query(StoryboardFrame).filter(StoryboardFrame.shot_id == shot.id).update(
        {StoryboardFrame.shot_id: None}, synchronize_session=False
    )
    db.delete(shot)


def _settings(db: DbDep, project_id: int) -> StoryboardSettings:
    row = db.query(StoryboardSettings).filter(StoryboardSettings.project_id == project_id).first()
    if row is None:
        row = StoryboardSettings(project_id=project_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _ai_images_last_day(db: DbDep, project_id: int) -> int:
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=24)
    return (
        db.query(StoryboardImage)
        .filter(
            StoryboardImage.project_id == project_id,
            StoryboardImage.source == "ai",
            StoryboardImage.created_at >= since,
        )
        .count()
    )


FRAME_FIELDS = (
    "visual_description", "character_positioning", "camera_framing", "environment",
    "lighting", "action", "audio_ref", "directors_note", "status",
)


def _storyboard_payload(db: DbDep, project_id: int) -> dict[str, Any]:
    frames = (
        db.query(StoryboardFrame)
        .filter(StoryboardFrame.project_id == project_id)
        .order_by(StoryboardFrame.position.asc(), StoryboardFrame.id.asc())
        .all()
    )
    images_by_frame: dict[int, list[dict[str, Any]]] = {}
    for image in db.query(StoryboardImage).filter(StoryboardImage.project_id == project_id).order_by(StoryboardImage.id.asc()):
        images_by_frame.setdefault(image.frame_id, []).append(
            {
                "id": image.id,
                "source": image.source,
                "created_at": image.created_at.isoformat() if isinstance(image.created_at, datetime) else None,
            }
        )
    settings = _settings(db, project_id)
    out_frames = []
    for frame in frames:
        item = {name: getattr(frame, name) for name in FRAME_FIELDS}
        item.update(
            {
                "id": frame.id,
                "shot_id": frame.shot_id,
                "scene_ref": frame.scene_ref,
                "selected_image_id": frame.selected_image_id,
                "images": images_by_frame.get(frame.id, []),
            }
        )
        out_frames.append(item)
    return {
        "settings": {"look": settings.look, "style_notes": settings.style_notes},
        "image_status": image_status(),
        "ai_images_last_24h": _ai_images_last_day(db, project_id),
        "frames": out_frames,
    }


def _frame_or_404(db: DbDep, project_id: int, frame_id: int) -> StoryboardFrame:
    frame = db.query(StoryboardFrame).filter(StoryboardFrame.id == frame_id, StoryboardFrame.project_id == project_id).first()
    if frame is None:
        raise HTTPException(status_code=404, detail="Frame not found.")
    return frame


def _delete_frame(db: DbDep, frame: StoryboardFrame) -> None:
    for image in db.query(StoryboardImage).filter(StoryboardImage.frame_id == frame.id).all():
        delete_image_file(frame.project_id, image.filename)
    db.query(StoryboardImage).filter(StoryboardImage.frame_id == frame.id).delete(synchronize_session=False)
    db.delete(frame)


def _next_position(db: DbDep, project_id: int) -> int:
    top = db.query(func.max(StoryboardFrame.position)).filter(StoryboardFrame.project_id == project_id).scalar()
    return 0 if top is None else top + 1


def _frame_from_shot(project_id: int, shot: Shot, position: int) -> StoryboardFrame:
    return StoryboardFrame(
        project_id=project_id,
        shot_id=shot.id,
        position=position,
        scene_ref=shot.scene_ref,
        visual_description=(shot.action or shot.subject)[:3000],
        character_positioning=shot.composition,
        camera_framing=f"{shot.shot_size}, {shot.camera_angle}, {shot.camera_movement}"[:200],
        environment=shot.scene_heading,
        lighting=shot.lighting,
        action=shot.action,
        audio_ref=shot.audio,
    )


# ---------- shot list ----------
@router.get(SL)
def get_shot_list(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    return _shot_payload(db, project_id)


@router.post(SL + "/shots", status_code=201)
def add_shot(project_id: int, body: ShotInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    scenes, *_ = _script_scenes(db, project_id)
    heading = next((s["heading"] for s in scenes if s["ref"] == body.scene_ref), None)
    if heading is None:
        raise HTTPException(status_code=422, detail="That scene is not in the script.")
    shot = Shot(
        project_id=project_id,
        scene_heading=heading[:300],
        shot_number=_next_number(db, project_id, body.scene_ref),
        source="manual",
        **body.model_dump(),
    )
    db.add(shot)
    db.commit()
    return _shot_payload(db, project_id)


@router.patch(SL + "/shots/{shot_id}")
def update_shot(project_id: int, shot_id: int, body: ShotUpdate, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    shot = _shot_or_404(db, project_id, shot_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(shot, field, value)
    db.commit()
    return _shot_payload(db, project_id)


@router.delete(SL + "/shots/{shot_id}")
def delete_shot(project_id: int, shot_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    _delete_shot(db, _shot_or_404(db, project_id, shot_id))
    db.commit()
    return _shot_payload(db, project_id)


@router.put(SL + "/order")
def reorder_shots(project_id: int, body: ShotOrderInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    shots = db.query(Shot).filter(Shot.project_id == project_id, Shot.scene_ref == body.scene_ref).all()
    if len(body.shot_ids) != len(set(body.shot_ids)) or set(body.shot_ids) != {s.id for s in shots}:
        raise HTTPException(status_code=422, detail="Include every shot of the scene exactly once.")
    by_id = {s.id: s for s in shots}
    for number, shot_id in enumerate(body.shot_ids, start=1):
        by_id[shot_id].shot_number = number
    db.commit()
    return _shot_payload(db, project_id)


@router.post(SL + "/suggest")
def suggest_scene_shots(project_id: int, body: ShotSuggestInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    scenes, elements, _label, _locked = _script_scenes(db, project_id)
    scene = next((s for s in scenes if s["ref"] == body.scene_ref), None)
    if scene is None:
        raise HTTPException(status_code=422, detail="That scene is not in the script.")
    existing = db.query(Shot).filter(Shot.project_id == project_id, Shot.scene_ref == body.scene_ref).all()
    if existing and not body.replace:
        raise HTTPException(status_code=409, detail="This scene already has shots. Replace only removes untouched suggestions; your own and approved shots stay.")
    if body.replace:
        for shot in existing:
            if shot.source in ("suggested", "ai") and shot.status == "proposed":
                _delete_shot(db, shot)
        db.flush()
    proposals = suggest_shots(scene["heading"], _scene_body(elements, scene["index"]))
    if not proposals:
        raise HTTPException(status_code=422, detail="Could not suggest shots for this scene.")
    number = _next_number(db, project_id, body.scene_ref)
    for item in proposals:
        db.add(
            Shot(
                project_id=project_id,
                scene_ref=body.scene_ref,
                scene_heading=scene["heading"][:300],
                shot_number=number,
                status="proposed",
                source="suggested",
                **item,
            )
        )
        number += 1
    db.commit()
    return _shot_payload(db, project_id)


# ---------- storyboard ----------
@router.get(SB)
def get_storyboard(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    return _storyboard_payload(db, project_id)


@router.patch(SB + "/settings")
def update_settings(project_id: int, body: SettingsInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    settings = _settings(db, project_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(settings, field, value)
    db.commit()
    return _storyboard_payload(db, project_id)


@router.post(SB + "/frames", status_code=201)
def add_frame(project_id: int, body: FrameInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    db.add(StoryboardFrame(project_id=project_id, position=_next_position(db, project_id), **body.model_dump()))
    db.commit()
    return _storyboard_payload(db, project_id)


@router.post(SB + "/frames/from-approved-shots")
def frames_from_approved_shots(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    scenes, *_ = _script_scenes(db, project_id)
    order = {scene["ref"]: i for i, scene in enumerate(scenes)}
    shots = db.query(Shot).filter(Shot.project_id == project_id, Shot.status == "approved").all()
    shots.sort(key=lambda s: (order.get(s.scene_ref, 10**6), s.shot_number, s.id))
    linked = {
        row[0]
        for row in db.query(StoryboardFrame.shot_id).filter(
            StoryboardFrame.project_id == project_id, StoryboardFrame.shot_id.isnot(None)
        )
    }
    position = _next_position(db, project_id)
    created = 0
    for shot in shots:
        if shot.id in linked:
            continue
        db.add(_frame_from_shot(project_id, shot, position))
        position += 1
        created += 1
    if created == 0:
        raise HTTPException(status_code=409, detail="No new approved shots. Approve shots in the Shot List first.")
    db.commit()
    return _storyboard_payload(db, project_id)


@router.patch(SB + "/frames/{frame_id}")
def update_frame(project_id: int, frame_id: int, body: FrameUpdate, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    frame = _frame_or_404(db, project_id, frame_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(frame, field, value)
    db.commit()
    return _storyboard_payload(db, project_id)


@router.delete(SB + "/frames/{frame_id}")
def delete_frame(project_id: int, frame_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    _delete_frame(db, _frame_or_404(db, project_id, frame_id))
    db.commit()
    return _storyboard_payload(db, project_id)


@router.put(SB + "/order")
def reorder_frames(project_id: int, body: FrameOrderInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    frames = db.query(StoryboardFrame).filter(StoryboardFrame.project_id == project_id).all()
    if len(body.frame_ids) != len(set(body.frame_ids)) or set(body.frame_ids) != {f.id for f in frames}:
        raise HTTPException(status_code=422, detail="Include every frame exactly once.")
    by_id = {f.id: f for f in frames}
    for position, frame_id in enumerate(body.frame_ids):
        by_id[frame_id].position = position
    db.commit()
    return _storyboard_payload(db, project_id)


@router.post(SB + "/frames/{frame_id}/upload")
def upload_frame_image(project_id: int, frame_id: int, db: DbDep, user: CurrentUserDep, file: UploadFile = File(...)):
    _owned_project(db, project_id, user)
    frame = _frame_or_404(db, project_id, frame_id)
    if db.query(StoryboardImage).filter(StoryboardImage.frame_id == frame.id).count() >= MAX_IMAGES_PER_FRAME:
        raise HTTPException(status_code=409, detail=f"A frame can hold up to {MAX_IMAGES_PER_FRAME} images. Delete some first.")
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status_code=422, detail="The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The image is larger than 8 MB.")
    if detect_image_type(data) is None:
        raise HTTPException(status_code=422, detail="Only PNG, JPEG or WEBP images are accepted.")
    filename = save_image(project_id, data)
    image = StoryboardImage(frame_id=frame.id, project_id=project_id, filename=filename, source="upload")
    db.add(image)
    db.flush()
    if frame.selected_image_id is None:
        frame.selected_image_id = image.id
    db.commit()
    return _storyboard_payload(db, project_id)


@router.post(SB + "/frames/{frame_id}/generate")
def generate_frame_images(project_id: int, frame_id: int, body: GenerateInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    frame = _frame_or_404(db, project_id, frame_id)
    status = image_status()
    if not status["configured"]:
        raise HTTPException(
            status_code=503,
            detail="AI image generation is not set up. Add IMAGE_API_KEY to backend/.env.images and restart the API. You can still upload your own images.",
        )
    room = max(0, status["daily_limit"] - _ai_images_last_day(db, project_id))
    if room <= 0:
        raise HTTPException(status_code=429, detail="Daily AI image limit reached for this project. Raise IMAGE_DAILY_LIMIT or try tomorrow.")
    existing = db.query(StoryboardImage).filter(StoryboardImage.frame_id == frame.id).count()
    count = min(body.count, room, MAX_IMAGES_PER_FRAME - existing)
    if count <= 0:
        raise HTTPException(status_code=409, detail=f"A frame can hold up to {MAX_IMAGES_PER_FRAME} images. Delete some first.")

    settings = _settings(db, project_id)
    prompt = build_prompt(
        {name: getattr(frame, name) for name in FRAME_FIELDS},
        {
            "setting": getattr(project, "setting", None),
            "period": getattr(project, "historical_period", None) or getattr(project, "time_period", None),
            "country": getattr(project, "country", None),
        },
        settings.look,
        settings.style_notes,
    )
    error: str | None = None
    generated = 0
    for _ in range(count):
        try:
            data = generate_image(prompt)
            if detect_image_type(data) is None:
                raise ImageGenerationError("The image service returned a file that is not a usable image.")
            filename = save_image(project_id, data)
        except ImageGenerationError as exc:
            error = str(exc)
            break
        image = StoryboardImage(frame_id=frame.id, project_id=project_id, filename=filename, source="ai", prompt=prompt)
        db.add(image)
        db.flush()
        generated += 1
        if frame.selected_image_id is None:
            frame.selected_image_id = image.id
    db.commit()
    if generated == 0 and error:
        raise HTTPException(status_code=502, detail=error)
    return {**_storyboard_payload(db, project_id), "error": error, "generated": generated}


@router.post(SB + "/frames/{frame_id}/images/{image_id}/select")
def select_frame_image(project_id: int, frame_id: int, image_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    frame = _frame_or_404(db, project_id, frame_id)
    image = db.query(StoryboardImage).filter(StoryboardImage.id == image_id, StoryboardImage.frame_id == frame.id).first()
    if image is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    frame.selected_image_id = image.id
    db.commit()
    return _storyboard_payload(db, project_id)


@router.delete(SB + "/frames/{frame_id}/images/{image_id}")
def delete_frame_image(project_id: int, frame_id: int, image_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    frame = _frame_or_404(db, project_id, frame_id)
    image = db.query(StoryboardImage).filter(StoryboardImage.id == image_id, StoryboardImage.frame_id == frame.id).first()
    if image is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    delete_image_file(project_id, image.filename)
    db.delete(image)
    db.flush()
    if frame.selected_image_id == image_id:
        replacement = (
            db.query(StoryboardImage).filter(StoryboardImage.frame_id == frame.id).order_by(StoryboardImage.id.desc()).first()
        )
        frame.selected_image_id = replacement.id if replacement else None
    db.commit()
    return _storyboard_payload(db, project_id)


@router.get(SB + "/images/{image_id}")
def get_image_file(project_id: int, image_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    image = db.query(StoryboardImage).filter(StoryboardImage.id == image_id, StoryboardImage.project_id == project_id).first()
    if image is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    path = image_path(project_id, image.filename)
    if path is None:
        raise HTTPException(status_code=404, detail="The image file is missing.")
    extension = image.filename.rsplit(".", 1)[-1]
    return FileResponse(path, media_type=MEDIA_TYPES.get(extension, "application/octet-stream"),
                        headers={"Cache-Control": "private, max-age=3600"})


@router.post(SL + "/suggest-ai")
def suggest_scene_shots_ai(project_id: int, body: ShotSuggestInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    scenes, elements, _label, _locked = _script_scenes(db, project_id)
    scene = next((s for s in scenes if s["ref"] == body.scene_ref), None)
    if scene is None:
        raise HTTPException(status_code=422, detail="That scene is not in the script.")
    existing = db.query(Shot).filter(Shot.project_id == project_id, Shot.scene_ref == body.scene_ref).all()
    if existing and not body.replace:
        raise HTTPException(status_code=409, detail="This scene already has shots. Redo replaces only untouched suggestions; your own and approved shots stay.")
    position = scenes.index(scene)
    previous_heading = scenes[position - 1]["heading"] if position > 0 else ""
    next_heading = scenes[position + 1]["heading"] if position + 1 < len(scenes) else ""
    try:
        proposals = suggest_shots_with_ai(
            {
                "title": str(project.title or ""),
                "genre": str(getattr(project, "genre", "") or ""),
                "setting": str(getattr(project, "setting", "") or ""),
                "period": str(getattr(project, "historical_period", "") or getattr(project, "time_period", "") or ""),
                "logline": str(getattr(project, "logline", "") or ""),
            },
            scene["heading"],
            _scene_body(elements, scene["index"]),
            previous_heading,
            next_heading,
        )
    except AIShotError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    if body.replace:  # only after the AI call succeeded, so a failure never removes anything
        for shot in existing:
            if shot.source in ("suggested", "ai") and shot.status == "proposed":
                _delete_shot(db, shot)
        db.flush()
    number = _next_number(db, project_id, body.scene_ref)
    for item in proposals:
        db.add(
            Shot(
                project_id=project_id,
                scene_ref=body.scene_ref,
                scene_heading=scene["heading"][:300],
                shot_number=number,
                status="proposed",
                source="ai",
                **item,
            )
        )
        number += 1
    db.commit()
    return _shot_payload(db, project_id)
