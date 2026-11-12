import io
import json
import re
import zipfile
from datetime import datetime, timezone
from typing import Any, Literal
from urllib.request import urlopen

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.ai.provider import create_chat_request, response_text
from app.core.auth import CurrentUserDep, DbDep
from app.models.feedback import FeedbackAnalysis
from app.models.packaging import (
    ExportPackage,
    PitchDeck,
    PitchDocument,
    PitchDocumentVersion,
    ProjectPlan,
    ProtectionChecklist,
    QueryLetter,
)
from app.models.phase1 import StoryBibleVersion
from app.models.project import Character, Project, ProductionType
from app.models.screenplay import Screenplay, ScreenplayVersion
from app.models.structure import StructureWorkspace

router = APIRouter(tags=["packaging"])

DOCUMENTS = {
    "logline": "Logline",
    "short-synopsis": "Short Synopsis",
    "one-page-synopsis": "One-Page Synopsis",
    "extended-synopsis": "Extended Synopsis",
    "treatment": "Treatment",
    "writer-statement": "Writer's Statement",
    "director-statement": "Director's Statement",
    "project-overview": "Project Overview",
    "audience-market": "Target Audience and Market Positioning",
    "comparable-films": "Comparable Films and Positioning",
    "production-potential": "Production Potential",
    "festival-strategy": "Festival Strategy Notes",
}
SLIDE_TYPES = {
    "Title", "Logline", "Story Premise", "Synopsis", "Main Characters", "Themes",
    "Visual Direction and Tone", "Genre and Audience", "Comparable Films",
    "Production Vision", "Writer Bio and Contact", "Custom",
}
QUERY_TYPES = {
    "literary-manager", "agent", "producer", "production-company", "studio",
    "development-organisation", "festival-or-fund",
}
QUERY_STATUSES = {"Draft", "Sent", "Replied", "Passed", "Requested script"}
PROTECTION_ITEMS = {
    "dated-export": "Save a dated export of your script.",
    "registration": "Check current rules and fees for the relevant national copyright authority or writers' registry. Nigerian writers may also review the Nigerian Copyright Commission's current guidance.",
    "watermarked-copy": "Share watermarked copies when appropriate.",
}


class ProjectPlanInput(BaseModel):
    plan: Literal["pitch", "produce", "both"]


class PitchDocumentInput(BaseModel):
    content: str = Field(max_length=100000)
    status: Literal["draft", "final"] = "draft"
    verified_comps: list[dict[str, str]] = Field(default_factory=list, max_length=50)


class PitchSuggestionInput(BaseModel):
    document_type: str
    verified_comps: list[str] = Field(default_factory=list, max_length=30)


class PitchDeckInput(BaseModel):
    template: Literal["dark-cinematic", "light-minimal", "warm-paper"] = "dark-cinematic"
    slides: list[dict[str, Any]] = Field(max_length=80)


class QueryLetterInput(BaseModel):
    letter_type: str
    recipient_name: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=200)
    personalization: str = Field(default="", max_length=5000)
    content: str = Field(default="", max_length=30000)
    status: Literal["Draft", "Sent", "Replied", "Passed", "Requested script"] = "Draft"
    tracking_notes: str = Field(default="", max_length=10000)


class QuerySuggestionInput(BaseModel):
    letter_type: str
    recipient_name: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=200)
    personalization: str = Field(default="", max_length=5000)


class ProtectionInput(BaseModel):
    completed: bool


class PackageExportInput(BaseModel):
    selection: list[str] = Field(max_length=20)
    script_version_id: int | None = None
    watermark: str = Field(default="", max_length=200)


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.owner_id == user.id,
    ).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _plan(db: DbDep, project: Project) -> ProjectPlan:
    item = db.query(ProjectPlan).filter(ProjectPlan.project_id == project.id).first()
    if item is None:
        item = ProjectPlan(project_id=project.id, plan="pitch")
        db.add(item)
        db.commit()
        db.refresh(item)
    return item


def _document_data(item: PitchDocument) -> dict[str, Any]:
    versions = sorted(item.versions, key=lambda version: version.version)
    return {
        "id": item.id,
        "document_type": item.document_type,
        "title": item.title,
        "content": item.content,
        "status": item.status,
        "verified_comps": item.verified_comps,
        "updated_at": item.updated_at,
        "versions": [{
            "id": version.id,
            "version": version.version,
            "status": version.status,
            "created_at": version.created_at,
        } for version in versions],
    }


@router.get("/api/v1/projects/{project_id}/packaging")
def get_packaging(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    plan = _plan(db, project)
    documents = db.query(PitchDocument).filter(PitchDocument.project_id == project.id).all()
    deck = db.query(PitchDeck).filter(PitchDeck.project_id == project.id).first()
    letters = db.query(QueryLetter).filter(QueryLetter.project_id == project.id).order_by(QueryLetter.updated_at.desc()).all()
    checklist = db.query(ProtectionChecklist).filter(ProtectionChecklist.project_id == project.id).all()
    checks = {item.item_key: item.completed for item in checklist}
    for key in PROTECTION_ITEMS:
        checks.setdefault(key, False)
    return {
        "project": {
            "title": project.title,
            "production_type": project.production_type.value,
            "genre": project.genre,
            "expected_duration": project.expected_duration,
            "setting": project.setting,
            "historical_period": project.historical_period,
            "target_audience": project.target_audience,
            "production_scale": project.production_scale,
            "country": project.country,
            "region": project.region,
        },
        "plan": plan.plan,
        "documents": [_document_data(item) for item in documents],
        "deck": {
            "template": deck.template,
            "slides": deck.slides,
        } if deck else {"template": "dark-cinematic", "slides": []},
        "query_letters": [{
            "id": letter.id,
            "letter_type": letter.letter_type,
            "recipient_name": letter.recipient_name,
            "company": letter.company,
            "personalization": letter.personalization,
            "content": letter.content,
            "status": letter.status,
            "tracking_notes": letter.tracking_notes,
            "status_date": letter.status_date,
            "updated_at": letter.updated_at,
        } for letter in letters],
        "protection": checks,
        "protection_descriptions": PROTECTION_ITEMS,
    }


@router.put("/api/v1/projects/{project_id}/packaging/plan")
def update_project_plan(project_id: int, body: ProjectPlanInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    plan = _plan(db, project)
    plan.plan = body.plan
    db.commit()
    return {"plan": plan.plan}


@router.put("/api/v1/projects/{project_id}/packaging/documents/{document_type}")
def save_pitch_document(
    project_id: int,
    document_type: str,
    body: PitchDocumentInput,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    if document_type not in DOCUMENTS:
        raise HTTPException(status_code=404, detail="Unknown pitch document.")
    document = db.query(PitchDocument).filter(
        PitchDocument.project_id == project.id,
        PitchDocument.document_type == document_type,
    ).first()
    if document is None:
        document = PitchDocument(
            project_id=project.id,
            document_type=document_type,
            title=DOCUMENTS[document_type],
        )
        db.add(document)
        db.flush()
    next_version = db.query(PitchDocumentVersion).filter(
        PitchDocumentVersion.document_id == document.id,
    ).count() + 1
    document.content = body.content
    document.status = body.status
    document.verified_comps = body.verified_comps
    db.add(PitchDocumentVersion(
        document_id=document.id,
        version=next_version,
        content=body.content,
        status=body.status,
    ))
    db.commit()
    db.refresh(document)
    return _document_data(document)


@router.post("/api/v1/projects/{project_id}/packaging/suggest")
def suggest_pitch_document(
    project_id: int,
    body: PitchSuggestionInput,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    if body.document_type not in DOCUMENTS:
        raise HTTPException(status_code=422, detail="Choose a supported pitch document type.")
    bible = db.query(StoryBibleVersion).filter(
        StoryBibleVersion.project_id == project.id,
    ).order_by(StoryBibleVersion.version.desc()).first()
    workspace = db.query(StructureWorkspace).filter(
        StructureWorkspace.project_id == project.id,
    ).first()
    script = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    payload = {
        "document_type": body.document_type,
        "project": {
            "title": project.title,
            "format": project.production_type.value,
            "genre": project.genre,
            "duration": project.expected_duration,
            "setting": project.setting,
            "period": project.historical_period,
            "audience": project.target_audience,
            "production_scale": project.production_scale,
            "country": project.country,
            "region": project.region,
        },
        "approved_story_bible": bible.snapshot if bible else None,
        "approved_treatment": workspace.treatment if workspace and workspace.treatment_status == "approved" else None,
        "approved_outline": workspace.scenes if workspace and workspace.outline_status == "approved" else None,
        "script_scene_headings": [
            item.get("text", "") for item in script.elements
            if item.get("type") == "scene_heading"
        ] if script else [],
        "verified_comps_supplied_by_owner": body.verified_comps,
        "critical_rules": [
            "Return exactly three alternatives with distinct emphasis.",
            "Mark every factual statement about a real comparable film 'Verify before use'.",
            "Do not invent writer credits, awards, laurels, representation, quotes, or contact details.",
            "Use placeholders such as [Add your credits] when owner details are absent.",
            "Mark production assumptions as estimates.",
            "Every output is a suggestion, not a final document.",
        ],
    }
    system = (
        "You prepare honest, owner-controlled film pitch materials. Do not invent personal credentials, "
        "real-world facts, documentary facts, or access. For documentary projects distinguish Confirmed from "
        "Needs Verification. Return only JSON: {\"alternatives\":[{\"emphasis\":\"...\",\"text\":\"...\"}]}. "
        "Return exactly three alternatives, each genuinely distinct. All output remains a suggestion."
    )
    request = create_chat_request([
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ], stream=False, temperature=0.6)
    try:
        with urlopen(request, timeout=90) as response:
            result = json.loads(response_text(json.load(response)))
    except HTTPException:
        raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Pitch suggestion failed. Check AI settings and retry.") from exc
    alternatives = result.get("alternatives") if isinstance(result, dict) else None
    if not isinstance(alternatives, list) or len(alternatives) != 3:
        raise HTTPException(status_code=502, detail="The AI did not return exactly three pitch alternatives.")
    for item in alternatives:
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            raise HTTPException(status_code=502, detail="The AI returned an invalid pitch alternative.")
        if body.document_type == "comparable-films":
            item["text"] = re.sub(
                r"(?m)^(?!.*Verify before use)(.*(?:\b(?:19|20)\d{2}\b|box office|award|grossed|released).*)$",
                r"\1 — Verify before use",
                item["text"],
                flags=re.IGNORECASE,
            )
        item["suggestion"] = True
    return {"suggestion": True, "document_type": body.document_type, "alternatives": alternatives}


@router.put("/api/v1/projects/{project_id}/packaging/deck")
def save_pitch_deck(project_id: int, body: PitchDeckInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    for slide in body.slides:
        if not isinstance(slide.get("title", ""), str) or not isinstance(slide.get("body", ""), str):
            raise HTTPException(status_code=422, detail="Each slide needs text title and body fields.")
        if slide.get("type") not in SLIDE_TYPES:
            raise HTTPException(status_code=422, detail="Choose a supported pitch deck slide type.")
        image = slide.get("image_data")
        if image is not None and (not isinstance(image, str) or len(image) > 8_000_000):
            raise HTTPException(status_code=422, detail="Slide image is invalid or exceeds the 6 MB limit.")
    deck = db.query(PitchDeck).filter(PitchDeck.project_id == project.id).first()
    if deck is None:
        deck = PitchDeck(project_id=project.id)
        db.add(deck)
    deck.template = body.template
    deck.slides = body.slides
    db.commit()
    return {"template": deck.template, "slides": deck.slides}


@router.post("/api/v1/projects/{project_id}/packaging/query-suggestions")
def suggest_query_letters(project_id: int, body: QuerySuggestionInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    if body.letter_type not in QUERY_TYPES:
        raise HTTPException(status_code=422, detail="Choose a supported query recipient type.")
    logline = db.query(PitchDocument).filter(
        PitchDocument.project_id == project.id,
        PitchDocument.document_type == "logline",
    ).first()
    credentials = db.query(PitchDocument).filter(
        PitchDocument.project_id == project.id,
        PitchDocument.document_type == "writer-statement",
    ).first()
    prompt = {
        "project": project.title,
        "genre": project.genre,
        "format": project.production_type.value,
        "recipient_type": body.letter_type,
        "recipient_name": body.recipient_name,
        "company": body.company,
        "owner_personalization": body.personalization,
        "logline": logline.content if logline else "",
        "owner_entered_credits": credentials.content if credentials else "",
    }
    system = (
        "Write three concise query letter alternatives (concise, story-led, credentials-led). Never invent "
        "recipient identities, company facts, addresses, contact details, submission rules, credits, awards "
        "or representation. Only use supplied owner data. Omit unknowns. Return JSON "
        "{\"alternatives\":[{\"emphasis\":\"...\",\"text\":\"...\"}]} with exactly three."
    )
    request = create_chat_request([
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
    ], stream=False, temperature=0.6)
    try:
        with urlopen(request, timeout=90) as response:
            result = json.loads(response_text(json.load(response)))
    except HTTPException:
        raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Query letter generation failed. Check AI settings and retry.") from exc
    alternatives = result.get("alternatives") if isinstance(result, dict) else None
    if not isinstance(alternatives, list) or len(alternatives) != 3:
        raise HTTPException(status_code=502, detail="The AI did not return exactly three query letter variants.")
    return {"suggestion": True, "alternatives": alternatives}


@router.post("/api/v1/projects/{project_id}/packaging/query-letters", status_code=201)
def create_query_letter(project_id: int, body: QueryLetterInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    if body.letter_type not in QUERY_TYPES:
        raise HTTPException(status_code=422, detail="Choose a supported query letter type.")
    letter = QueryLetter(project_id=project.id, **body.model_dump())
    if body.status != "Draft":
        letter.status_date = datetime.now(timezone.utc)
    db.add(letter)
    db.commit()
    db.refresh(letter)
    return {"id": letter.id, **body.model_dump(), "status_date": letter.status_date}


@router.patch("/api/v1/projects/{project_id}/packaging/query-letters/{letter_id}")
def update_query_letter(
    project_id: int,
    letter_id: int,
    body: QueryLetterInput,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    letter = db.query(QueryLetter).filter(
        QueryLetter.project_id == project.id,
        QueryLetter.id == letter_id,
    ).first()
    if letter is None:
        raise HTTPException(status_code=404, detail="Query letter not found.")
    for key, value in body.model_dump().items():
        setattr(letter, key, value)
    letter.status_date = datetime.now(timezone.utc) if body.status != "Draft" else None
    db.commit()
    return {"id": letter.id, **body.model_dump(), "status_date": letter.status_date}


@router.put("/api/v1/projects/{project_id}/packaging/protection/{item_key}")
def update_protection_item(
    project_id: int,
    item_key: str,
    body: ProtectionInput,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    if item_key not in PROTECTION_ITEMS:
        raise HTTPException(status_code=404, detail="Protection checklist item not found.")
    item = db.query(ProtectionChecklist).filter(
        ProtectionChecklist.project_id == project.id,
        ProtectionChecklist.item_key == item_key,
    ).first()
    if item is None:
        item = ProtectionChecklist(project_id=project.id, item_key=item_key)
        db.add(item)
    item.completed = body.completed
    db.commit()
    return {"item_key": item.item_key, "completed": item.completed}


def _pdf_bytes(title: str, text: str, watermark: str = "") -> bytes:
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="PDF export requires reportlab. Install the backend requirements and restart the API.",
        ) from exc
    output = io.BytesIO()
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 18)]
    for paragraph in text.splitlines():
        story.append(Paragraph(paragraph.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") or "&nbsp;", styles["BodyText"]))
        story.append(Spacer(1, 6))
    document = SimpleDocTemplate(output, pagesize=letter, title=title)
    def draw_watermark(canvas, _doc):
        if watermark:
            canvas.saveState()
            canvas.setFillColorRGB(0.75, 0.75, 0.75)
            canvas.setFont("Helvetica", 9)
            canvas.drawString(40, 20, watermark[:200])
            canvas.restoreState()
    document.build(story, onFirstPage=draw_watermark, onLaterPages=draw_watermark)
    return output.getvalue()


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-") or "ScriptForge"


@router.get("/api/v1/projects/{project_id}/packaging/documents/{document_type}/pdf")
def export_pitch_pdf(project_id: int, document_type: str, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    document = db.query(PitchDocument).filter(
        PitchDocument.project_id == project.id,
        PitchDocument.document_type == document_type,
    ).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Pitch document not found.")
    if document.status != "final":
        raise HTTPException(status_code=409, detail="Finalize the pitch document before exporting it.")
    data = _pdf_bytes(document.title, document.content)
    return Response(
        data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{_safe_name(document.title)}.pdf"'},
    )


@router.get("/api/v1/projects/{project_id}/packaging/deck.pptx")
def export_pitch_deck(project_id: int, db: DbDep, user: CurrentUserDep):
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="PowerPoint export requires python-pptx. Install the backend requirements and restart the API.",
        ) from exc

    project = _owned_project(db, project_id, user)
    deck = db.query(PitchDeck).filter(PitchDeck.project_id == project.id).first()
    if deck is None or not deck.slides:
        raise HTTPException(status_code=409, detail="Add at least one slide before exporting the pitch deck.")
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)
    for data in deck.slides:
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        if deck.template == "dark-cinematic":
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor(20, 25, 34)
            color = RGBColor(255, 255, 255)
        elif deck.template == "warm-paper":
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor(246, 239, 223)
            color = RGBColor(49, 40, 32)
        else:
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor(255, 255, 255)
            color = RGBColor(32, 38, 45)
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.55), Inches(11.7), Inches(1.0))
        title_paragraph = title_box.text_frame.paragraphs[0]
        title_paragraph.text = str(data.get("title") or data.get("type") or "")
        title_paragraph.font.size = Pt(30)
        title_paragraph.font.bold = True
        title_paragraph.font.color.rgb = color
        body_box = slide.shapes.add_textbox(Inches(0.9), Inches(1.8), Inches(11.4), Inches(4.5))
        paragraph = body_box.text_frame.paragraphs[0]
        paragraph.text = str(data.get("body", ""))
        paragraph.font.size = Pt(20)
        paragraph.font.color.rgb = color
        notes = data.get("speaker_notes")
        if isinstance(notes, str) and notes:
            slide.notes_slide.notes_text_frame.text = notes
        image_data = data.get("image_data")
        if isinstance(image_data, str) and image_data.startswith("data:image/"):
            import base64
            try:
                _header, encoded = image_data.split(",", 1)
                raw_image = base64.b64decode(encoded, validate=True)
                slide.shapes.add_picture(io.BytesIO(raw_image), Inches(8.5), Inches(4.7), width=Inches(3.2))
            except (ValueError, OSError):
                raise HTTPException(status_code=422, detail="A slide image could not be decoded for PPTX export.")
    output = io.BytesIO()
    presentation.save(output)
    return Response(
        output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="{_safe_name(project.title)}-pitch-deck.pptx"'},
    )


@router.post("/api/v1/projects/{project_id}/packaging/export-package")
def export_package(project_id: int, body: PackageExportInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    if not body.selection:
        raise HTTPException(status_code=422, detail="Select at least one package component.")
    package_files: dict[str, bytes] = {}
    missing: list[str] = []
    for item in body.selection:
        if item == "pitch-deck":
            deck = db.query(PitchDeck).filter(PitchDeck.project_id == project.id).first()
            if not deck or not deck.slides:
                missing.append("Pitch deck: no slides have been added")
            else:
                try:
                    from reportlab.lib.pagesizes import letter
                    from reportlab.lib.styles import getSampleStyleSheet
                    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
                except ImportError as exc:
                    raise HTTPException(
                        status_code=503,
                        detail="Package PDF export requires reportlab. Install the backend requirements and restart the API.",
                    ) from exc
                output = io.BytesIO()
                styles = getSampleStyleSheet()
                story = []
                for slide in deck.slides:
                    story.extend([
                        Paragraph(str(slide.get("title") or slide.get("type") or ""), styles["Title"]),
                        Paragraph(str(slide.get("body", "")).replace("&", "&amp;").replace("<", "&lt;"), styles["BodyText"]),
                        Spacer(1, 20),
                    ])
                SimpleDocTemplate(output, pagesize=letter, title=f"{project.title} Pitch Deck").build(story)
                package_files["pitch-deck.pdf"] = output.getvalue()
            continue
        if item == "script":
            screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
            version = db.query(ScreenplayVersion).filter(
                ScreenplayVersion.id == body.script_version_id,
                ScreenplayVersion.screenplay_id == screenplay.id if screenplay else False,
            ).first() if body.script_version_id else None
            if not version:
                missing.append("Script: choose a valid saved version")
            else:
                rendered = "\n\n".join(element.get("text", "") for element in version.elements)
                package_files[f"script-{_safe_name(version.label)}.pdf"] = _pdf_bytes(
                    f"{project.title} · {version.label}", rendered, body.watermark,
                )
            continue
        document = db.query(PitchDocument).filter(
            PitchDocument.project_id == project.id,
            PitchDocument.document_type == item,
        ).first()
        if document is None:
            missing.append(f"{DOCUMENTS.get(item, item)}: not created")
        elif document.status != "final":
            missing.append(f"{document.title}: still draft")
        else:
            package_files[f"{_safe_name(document.title)}.pdf"] = _pdf_bytes(document.title, document.content)
    package = ExportPackage(
        project_id=project.id,
        selection=body.selection,
        watermark=body.watermark,
        summary={"missing": missing, "included": list(package_files)},
    )
    db.add(package)
    db.flush()
    package_files["package-summary.txt"] = (
        "Included:\n" + "\n".join(package_files.keys()) + "\n\nMissing or in draft:\n" + "\n".join(missing)
    ).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for filename, content in package_files.items():
            archive.writestr(filename, content)
    db.commit()
    return Response(
        output.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{_safe_name(project.title)}-submission.zip"'},
    )
