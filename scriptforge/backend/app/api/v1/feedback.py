import hashlib
import json
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Literal

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field

from app.ai.provider import create_chat_request, response_text
from app.core.auth import CurrentUserDep, DbDep
from app.core.config import settings
from app.models.feedback import (
    FeedbackAnalysis,
    FeedbackProposedEdit,
    FeedbackTask,
    ReviewAccessAttempt,
    ReviewAssessment,
    ReviewComment,
    ReviewerInvitation,
    ReviewSession,
)
from app.models.phase1 import ProjectNote, StoryBibleVersion
from app.models.project import Character, Project, ProductionType
from app.models.screenplay import RewriteReport, RewriteTask, Screenplay, ScreenplayVersion
from app.models.structure import StructureWorkspace

router = APIRouter(tags=["feedback"])
REVIEW_COOKIE = "scriptforge_review_session"
REVIEW_SESSION_DAYS = 30
CATEGORIES = {
    "scene", "character", "dialogue", "story-structure", "pacing",
    "continuity", "production", "general",
}
RATINGS = {
    "story", "structure", "characters", "dialogue",
    "pacing", "originality", "production_potential",
}


class InvitationCreate(BaseModel):
    email: EmailStr
    version_id: int
    message: str = Field(default="", max_length=2000)
    expires_at: datetime | None = None
    allow_pdf: bool = False
    require_account: bool = False
    documents: dict[str, bool] = Field(default_factory=dict)


class InvitationUpdate(BaseModel):
    status: Literal["revoked", "pending"] | None = None
    allow_pdf: bool | None = None
    require_account: bool | None = None
    documents: dict[str, bool] | None = None


class ReviewAccessRequest(BaseModel):
    token: str = Field(min_length=30, max_length=200)
    name: str = Field(min_length=1, max_length=120)
    decision: Literal["accept", "decline"] = "accept"


class ReviewCommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    category: str = Field(default="general", max_length=50)
    element_id: str | None = Field(default=None, max_length=80)
    quoted_text: str = Field(default="", max_length=10000)
    suggested_replacement: str | None = Field(default=None, max_length=10000)
    parent_id: int | None = None


class AssessmentInput(BaseModel):
    ratings: dict[str, int]
    strengths: str = Field(default="", max_length=10000)
    weaknesses: str = Field(default="", max_length=10000)
    confusion: str = Field(default="", max_length=10000)
    recommendation: Literal["Not ready", "Needs work", "Promising", "Ready"] = "Needs work"
    submit: bool = False


class OwnerCommentUpdate(BaseModel):
    status: Literal["open", "accepted-as-note", "dismissed", "resolved"] | None = None
    share_with_reviewers: bool | None = None
    owner_reply: str | None = Field(default=None, max_length=5000)
    reply_visible: bool = False


class ProposedEditCreate(BaseModel):
    element_id: str = Field(min_length=1, max_length=80)
    original_text: str = Field(min_length=1, max_length=20000)
    replacement_text: str = Field(min_length=1, max_length=20000)


class ProposedEditDecision(BaseModel):
    action: Literal["approve", "dismiss"]


class FeedbackAnalyzeRequest(BaseModel):
    use_ai: bool = True


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.owner_id == user.id,
    ).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _invitation_owner(db: DbDep, project: Project, invitation_id: int) -> ReviewerInvitation:
    invitation = db.query(ReviewerInvitation).filter(
        ReviewerInvitation.id == invitation_id,
        ReviewerInvitation.project_id == project.id,
    ).first()
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    return invitation


def _invitation_data(invitation: ReviewerInvitation) -> dict[str, Any]:
    expires_at = _utc(invitation.expires_at)
    status = invitation.status
    if status == "pending" and expires_at and expires_at <= datetime.now(timezone.utc):
        status = "expired"
    version = invitation.assigned_version_id
    return {
        "id": invitation.id,
        "email": invitation.email,
        "version_id": version,
        "permissions": invitation.permissions,
        "status": status,
        "expires_at": expires_at,
        "require_account": invitation.require_account,
        "reviewer_name": invitation.reviewer_name,
        "created_at": invitation.created_at,
        "last_sent_at": invitation.last_sent_at,
    }


def _send_invite(invitation: ReviewerInvitation, token: str, message_text: str) -> bool:
    if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
        return False
    message = EmailMessage()
    message["Subject"] = "You are invited to review a ScriptForge screenplay"
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = invitation.email
    link = f"{settings.FRONTEND_URL.rstrip('/')}/review?token={token}"
    message.set_content(
        f"{message_text.strip()}\n\nReview this screenplay using the secure link:\n{link}\n"
        "This invitation link is private. Do not forward it to anyone else."
    )
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            smtp.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not send the invitation email. Check SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL.",
        ) from exc
    return True


@router.post("/api/v1/projects/{project_id}/feedback/invitations", status_code=201)
def create_invitation(
    project_id: int,
    body: InvitationCreate,
    request: Request,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    now = datetime.now(timezone.utc)
    recent = db.query(ReviewerInvitation).filter(
        ReviewerInvitation.project_id == project.id,
        ReviewerInvitation.created_at >= now - timedelta(hours=24),
    ).count()
    if recent >= 30:
        raise HTTPException(status_code=429, detail="Invitation limit reached. Try again tomorrow.")
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    version = db.query(ScreenplayVersion).filter(
        ScreenplayVersion.id == body.version_id,
        ScreenplayVersion.screenplay_id == screenplay.id if screenplay else False,
    ).first()
    if version is None:
        raise HTTPException(status_code=404, detail="Choose a version of this project's screenplay.")
    if body.expires_at and _utc(body.expires_at) <= now:
        raise HTTPException(status_code=422, detail="Invitation expiry must be in the future.")
    allowed_docs = {"logline", "synopsis", "treatment", "character_profiles", "outline"}
    unknown_docs = set(body.documents) - allowed_docs
    if unknown_docs:
        raise HTTPException(status_code=422, detail="One or more requested document permissions are unsupported.")
    token = secrets.token_urlsafe(48)
    invitation = ReviewerInvitation(
        project_id=project.id,
        email=str(body.email).strip().lower(),
        assigned_version_id=version.id,
        permissions={
            "allow_pdf": body.allow_pdf,
            "documents": {name: bool(body.documents.get(name, False)) for name in allowed_docs},
            "share_reviewer_comments": False,
        },
        token_hash=_hash(token),
        status="pending",
        expires_at=body.expires_at,
        require_account=body.require_account,
        personal_message=body.message,
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    email_sent = _send_invite(invitation, token, body.message)
    response = {
        **_invitation_data(invitation),
        "email_sent": email_sent,
        "invite_url": None if email_sent else f"{settings.FRONTEND_URL.rstrip('/')}/review?token={token}",
    }
    return response


@router.get("/api/v1/projects/{project_id}/feedback/invitations")
def list_invitations(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    invitations = db.query(ReviewerInvitation).filter(
        ReviewerInvitation.project_id == project.id,
    ).order_by(ReviewerInvitation.created_at.desc()).limit(200).all()
    return [_invitation_data(item) for item in invitations]


@router.patch("/api/v1/projects/{project_id}/feedback/invitations/{invitation_id}")
def update_invitation(
    project_id: int,
    invitation_id: int,
    body: InvitationUpdate,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    invitation = _invitation_owner(db, project, invitation_id)
    if body.status == "revoked":
        invitation.status = "revoked"
        invitation.token_hash = None
        invitation.permissions = {**invitation.permissions, "revoked_at": datetime.now(timezone.utc).isoformat()}
        db.query(ReviewSession).filter(ReviewSession.invitation_id == invitation.id).delete()
    elif body.status == "pending":
        token = secrets.token_urlsafe(48)
        invitation.token_hash = _hash(token)
        invitation.status = "pending"
        invitation.last_sent_at = datetime.now(timezone.utc)
        email_sent = _send_invite(invitation, token, invitation.personal_message)
    else:
        email_sent = None
    permissions = dict(invitation.permissions)
    if body.allow_pdf is not None:
        permissions["allow_pdf"] = body.allow_pdf
    if body.documents is not None:
        allowed_docs = {"logline", "synopsis", "treatment", "character_profiles", "outline"}
        if set(body.documents) - allowed_docs:
            raise HTTPException(status_code=422, detail="One or more document permissions are unsupported.")
        permissions["documents"] = {name: bool(body.documents.get(name, False)) for name in allowed_docs}
    invitation.permissions = permissions
    if body.require_account is not None:
        invitation.require_account = body.require_account
    db.commit()
    data = _invitation_data(invitation)
    if body.status == "pending":
        data["email_sent"] = email_sent
        data["invite_url"] = None if email_sent else f"{settings.FRONTEND_URL.rstrip('/')}/review?token={token}"
    return data


def _rate_limit(db: DbDep, request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    client_hash = _hash(client)
    now = datetime.now(timezone.utc)
    attempt = db.query(ReviewAccessAttempt).filter(ReviewAccessAttempt.client_hash == client_hash).first()
    if attempt is None:
        attempt = ReviewAccessAttempt(client_hash=client_hash, window_started_at=now, attempts=0)
        db.add(attempt)
    started = _utc(attempt.window_started_at) or now
    if now - started >= timedelta(minutes=15):
        attempt.window_started_at = now
        attempt.attempts = 0
    if attempt.attempts >= 20:
        db.commit()
        raise HTTPException(status_code=429, detail="Too many review link attempts. Try again in 15 minutes.")
    attempt.attempts += 1
    db.commit()


def _review_context(db: DbDep, review_cookie: str | None):
    if not review_cookie:
        raise HTTPException(status_code=401, detail="Open your review invitation link to continue.")
    session = db.query(ReviewSession).filter(ReviewSession.token_hash == _hash(review_cookie)).first()
    if session is None or (_utc(session.expires_at) or datetime.min.replace(tzinfo=timezone.utc)) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Your reviewer session has expired. Ask the owner for a new link.")
    invitation = db.query(ReviewerInvitation).filter(
        ReviewerInvitation.id == session.invitation_id,
        ReviewerInvitation.status == "accepted",
    ).first()
    if invitation is None:
        raise HTTPException(status_code=403, detail="This review invitation is no longer active.")
    expires = _utc(invitation.expires_at)
    if expires and expires <= datetime.now(timezone.utc):
        raise HTTPException(status_code=403, detail="This review invitation has expired.")
    return session, invitation


@router.post("/api/v1/review/respond")
def respond_to_invitation(
    body: ReviewAccessRequest,
    request: Request,
    response: Response,
    db: DbDep,
):
    _rate_limit(db, request)
    invitation = db.query(ReviewerInvitation).filter(
        ReviewerInvitation.token_hash == _hash(body.token),
        ReviewerInvitation.status == "pending",
    ).first()
    expires = _utc(invitation.expires_at) if invitation else None
    if invitation is None or (expires and expires <= datetime.now(timezone.utc)):
        if invitation and expires and expires <= datetime.now(timezone.utc):
            invitation.status = "expired"
            db.commit()
        raise HTTPException(status_code=404, detail="This invitation is invalid, expired, or revoked.")
    if body.decision == "decline":
        invitation.status = "declined"
        invitation.token_hash = None
        db.commit()
        return {"status": "declined"}
    if invitation.require_account:
        raise HTTPException(status_code=409, detail="This invitation requires an account. Sign in with the invited email to accept.")
    screenplay = db.query(ScreenplayVersion).filter(
        ScreenplayVersion.id == invitation.assigned_version_id,
    ).first()
    if screenplay is None:
        raise HTTPException(status_code=404, detail="The assigned screenplay version is no longer available.")
    raw_session = secrets.token_urlsafe(48)
    invitation.status = "accepted"
    invitation.reviewer_name = body.name.strip()
    invitation.token_hash = None
    db.add(ReviewSession(
        invitation_id=invitation.id,
        token_hash=_hash(raw_session),
        expires_at=datetime.now(timezone.utc) + timedelta(days=REVIEW_SESSION_DAYS),
    ))
    db.commit()
    response.set_cookie(
        REVIEW_COOKIE,
        raw_session,
        max_age=REVIEW_SESSION_DAYS * 86400,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return {"status": "accepted"}


def _permitted_documents(db: DbDep, invitation: ReviewerInvitation, project: Project) -> dict[str, Any]:
    permissions = invitation.permissions.get("documents", {})
    documents: dict[str, Any] = {}
    if permissions.get("logline"):
        bible = db.query(StoryBibleVersion).filter(
            StoryBibleVersion.project_id == project.id,
        ).order_by(StoryBibleVersion.version.desc()).first()
        if bible:
            documents["logline"] = bible.snapshot.get("sections", {}).get("logline", "")
    if permissions.get("synopsis"):
        documents["synopsis"] = project.synopsis or ""
    workspace = db.query(StructureWorkspace).filter(
        StructureWorkspace.project_id == project.id,
    ).first()
    if permissions.get("treatment") and workspace:
        documents["treatment"] = workspace.treatment if workspace.treatment_status == "approved" else ""
    if permissions.get("outline") and workspace:
        documents["outline"] = workspace.scenes if workspace.outline_status == "approved" else []
    if permissions.get("character_profiles"):
        bible = db.query(StoryBibleVersion).filter(
            StoryBibleVersion.project_id == project.id,
        ).order_by(StoryBibleVersion.version.desc()).first()
        documents["character_profiles"] = bible.snapshot.get("characters", []) if bible else []
    return documents


@router.get("/api/v1/review/session")
def reviewer_session(
    db: DbDep,
    review_cookie: str | None = Cookie(default=None, alias=REVIEW_COOKIE),
):
    _session, invitation = _review_context(db, review_cookie)
    project = db.query(Project).filter(Project.id == invitation.project_id).first()
    version = db.query(ScreenplayVersion).filter(
        ScreenplayVersion.id == invitation.assigned_version_id,
    ).first()
    if project is None or version is None:
        raise HTTPException(status_code=404, detail="The assigned review material is unavailable.")
    return {
        "project_title": project.title,
        "reviewer_name": invitation.reviewer_name or "Reviewer",
        "version": {"label": version.label, "created_at": version.created_at, "elements": version.elements},
        "documents": _permitted_documents(db, invitation, project),
        "allow_pdf": bool(invitation.permissions.get("allow_pdf")),
        "submitted": bool(
            db.query(ReviewAssessment.submitted).filter(
                ReviewAssessment.invitation_id == invitation.id,
            ).scalar()
        ),
    }


@router.get("/api/v1/review/comments")
def reviewer_comments(
    db: DbDep,
    review_cookie: str | None = Cookie(default=None, alias=REVIEW_COOKIE),
):
    _session, invitation = _review_context(db, review_cookie)
    comments = db.query(ReviewComment).filter(
        ReviewComment.invitation_id == invitation.id,
    ).order_by(ReviewComment.created_at.asc()).all()
    if invitation.permissions.get("share_reviewer_comments"):
        comments = db.query(ReviewComment).join(
            ReviewerInvitation, ReviewerInvitation.id == ReviewComment.invitation_id,
        ).filter(
            ReviewerInvitation.project_id == invitation.project_id,
            ReviewComment.shared_with_reviewers.is_(True),
        ).order_by(ReviewComment.created_at.asc()).all()
    return [_comment_data(item, include_owner_reply=True) for item in comments]


def _comment_data(comment: ReviewComment, *, include_owner_reply: bool = False) -> dict[str, Any]:
    return {
        "id": comment.id,
        "parent_id": comment.parent_id,
        "element_id": comment.element_id,
        "quoted_text": comment.quoted_text,
        "text": comment.text,
        "category": comment.category,
        "suggested_replacement": comment.suggested_replacement,
        "status": comment.status,
        "owner_reply": comment.owner_reply if include_owner_reply and comment.owner_reply_visible else None,
        "created_at": comment.created_at.isoformat() if isinstance(comment.created_at, datetime) else comment.created_at,
    }


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (set, tuple)):
        return list(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


@router.post("/api/v1/review/comments", status_code=201)
def create_reviewer_comment(
    body: ReviewCommentCreate,
    db: DbDep,
    review_cookie: str | None = Cookie(default=None, alias=REVIEW_COOKIE),
):
    _session, invitation = _review_context(db, review_cookie)
    if db.query(ReviewAssessment.submitted).filter(
        ReviewAssessment.invitation_id == invitation.id,
        ReviewAssessment.submitted.is_(True),
    ).first():
        raise HTTPException(status_code=409, detail="Your submitted review is locked.")
    if body.category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="Choose a supported review category.")
    version = db.query(ScreenplayVersion).filter(
        ScreenplayVersion.id == invitation.assigned_version_id,
    ).first()
    elements = version.elements if version else []
    if body.element_id and not any(item.get("id") == body.element_id for item in elements):
        raise HTTPException(status_code=422, detail="The selected passage is not in your assigned script version.")
    if body.quoted_text and body.element_id:
        element = next(item for item in elements if item.get("id") == body.element_id)
        if body.quoted_text not in element.get("text", ""):
            raise HTTPException(status_code=409, detail="The highlighted text does not match your assigned version.")
    parent_id = body.parent_id
    if parent_id:
        parent = db.query(ReviewComment).filter(
            ReviewComment.id == parent_id,
            ReviewComment.invitation_id == invitation.id,
        ).first()
        if parent is None:
            raise HTTPException(status_code=404, detail="Comment thread not found.")
    comment = ReviewComment(
        invitation_id=invitation.id,
        parent_id=parent_id,
        version_id=invitation.assigned_version_id,
        element_id=body.element_id,
        quoted_text=body.quoted_text,
        text=body.text,
        category=body.category,
        suggested_replacement=body.suggested_replacement,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return _comment_data(comment)


@router.put("/api/v1/review/assessment")
def save_assessment(
    body: AssessmentInput,
    db: DbDep,
    review_cookie: str | None = Cookie(default=None, alias=REVIEW_COOKIE),
):
    _session, invitation = _review_context(db, review_cookie)
    existing = db.query(ReviewAssessment).filter(
        ReviewAssessment.invitation_id == invitation.id,
    ).first()
    if existing and existing.submitted:
        raise HTTPException(status_code=409, detail="Your assessment was submitted and is locked.")
    if set(body.ratings) != RATINGS or any(value < 1 or value > 5 for value in body.ratings.values()):
        raise HTTPException(status_code=422, detail="Provide a 1–5 rating for every assessment category.")
    now = datetime.now(timezone.utc)
    assessment = existing or ReviewAssessment(invitation_id=invitation.id)
    assessment.ratings = body.ratings
    assessment.strengths = body.strengths
    assessment.weaknesses = body.weaknesses
    assessment.confusion = body.confusion
    assessment.recommendation = body.recommendation
    if body.submit:
        assessment.submitted = True
        assessment.submitted_at = now
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return {
        "ratings": assessment.ratings,
        "strengths": assessment.strengths,
        "weaknesses": assessment.weaknesses,
        "confusion": assessment.confusion,
        "recommendation": assessment.recommendation,
        "submitted": assessment.submitted,
        "submitted_at": assessment.submitted_at,
    }


@router.get("/api/v1/review/assessment")
def get_reviewer_assessment(
    db: DbDep,
    review_cookie: str | None = Cookie(default=None, alias=REVIEW_COOKIE),
):
    _session, invitation = _review_context(db, review_cookie)
    assessment = db.query(ReviewAssessment).filter(
        ReviewAssessment.invitation_id == invitation.id,
    ).first()
    if assessment is None:
        return None
    return {
        "ratings": assessment.ratings,
        "strengths": assessment.strengths,
        "weaknesses": assessment.weaknesses,
        "confusion": assessment.confusion,
        "recommendation": assessment.recommendation,
        "submitted": assessment.submitted,
        "submitted_at": assessment.submitted_at,
    }


@router.get("/api/v1/projects/{project_id}/feedback")
def owner_feedback(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    comments = db.query(ReviewComment).join(
        ReviewerInvitation, ReviewerInvitation.id == ReviewComment.invitation_id,
    ).filter(ReviewerInvitation.project_id == project.id).order_by(ReviewComment.created_at.desc()).limit(1000).all()
    invitations = db.query(ReviewerInvitation).filter(ReviewerInvitation.project_id == project.id).all()
    names = {item.id: item.reviewer_name or item.email for item in invitations}
    assessments = db.query(ReviewAssessment).join(
        ReviewerInvitation, ReviewerInvitation.id == ReviewAssessment.invitation_id,
    ).filter(
        ReviewerInvitation.project_id == project.id,
        ReviewAssessment.submitted.is_(True),
    ).all()
    return {
        "comments": [{**_comment_data(item, include_owner_reply=True), "reviewer": names.get(item.invitation_id)} for item in comments],
        "assessments": [{
            "invitation_id": item.invitation_id,
            "reviewer": names.get(item.invitation_id),
            "ratings": item.ratings,
            "strengths": item.strengths,
            "weaknesses": item.weaknesses,
            "confusion": item.confusion,
            "recommendation": item.recommendation,
            "submitted_at": item.submitted_at,
        } for item in assessments],
    }


@router.patch("/api/v1/projects/{project_id}/feedback/comments/{comment_id}")
def update_owner_comment(
    project_id: int,
    comment_id: int,
    body: OwnerCommentUpdate,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    comment = db.query(ReviewComment).join(
        ReviewerInvitation, ReviewerInvitation.id == ReviewComment.invitation_id,
    ).filter(
        ReviewComment.id == comment_id,
        ReviewerInvitation.project_id == project.id,
    ).first()
    if comment is None:
        raise HTTPException(status_code=404, detail="Feedback item not found.")
    if body.status:
        comment.status = body.status
    if body.share_with_reviewers is not None:
        comment.shared_with_reviewers = body.share_with_reviewers
    if body.owner_reply is not None:
        comment.owner_reply = body.owner_reply
        comment.owner_reply_visible = body.reply_visible
    db.commit()
    db.refresh(comment)
    return _comment_data(comment, include_owner_reply=True)


@router.post("/api/v1/projects/{project_id}/feedback/comments/{comment_id}/tasks", status_code=201)
def create_feedback_task(project_id: int, comment_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    comment = db.query(ReviewComment).join(
        ReviewerInvitation, ReviewerInvitation.id == ReviewComment.invitation_id,
    ).filter(
        ReviewComment.id == comment_id,
        ReviewerInvitation.project_id == project.id,
    ).first()
    if comment is None:
        raise HTTPException(status_code=404, detail="Feedback item not found.")
    task = FeedbackTask(
        project_id=project.id,
        comment_id=comment.id,
        description=comment.text,
    )
    comment.status = "task-created"
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"id": task.id, "description": task.description, "status": task.status}


@router.post("/api/v1/projects/{project_id}/feedback/comments/{comment_id}/proposed-edits", status_code=201)
def create_proposed_edit(
    project_id: int,
    comment_id: int,
    body: ProposedEditCreate,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    comment = db.query(ReviewComment).join(
        ReviewerInvitation, ReviewerInvitation.id == ReviewComment.invitation_id,
    ).filter(
        ReviewComment.id == comment_id,
        ReviewerInvitation.project_id == project.id,
    ).first()
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    element = next(
        (item for item in screenplay.elements if item.get("id") == body.element_id),
        None,
    ) if screenplay else None
    if comment is None or element is None:
        raise HTTPException(status_code=404, detail="Feedback item or current screenplay passage not found.")
    edit = FeedbackProposedEdit(
        project_id=project.id,
        comment_id=comment.id,
        version_id=comment.version_id,
        element_id=body.element_id,
        original_text=body.original_text,
        replacement_text=body.replacement_text,
    )
    db.add(edit)
    db.commit()
    db.refresh(edit)
    return {"id": edit.id, "status": edit.status, "conflict": body.original_text not in element.get("text", "")}


@router.post("/api/v1/projects/{project_id}/feedback/proposed-edits/{edit_id}")
def decide_proposed_edit(
    project_id: int,
    edit_id: int,
    body: ProposedEditDecision,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    edit = db.query(FeedbackProposedEdit).filter(
        FeedbackProposedEdit.id == edit_id,
        FeedbackProposedEdit.project_id == project.id,
    ).first()
    if edit is None:
        raise HTTPException(status_code=404, detail="Proposed edit not found.")
    if body.action == "dismiss":
        edit.status = "dismissed"
        db.commit()
        return {"status": edit.status}
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    element = next(
        (item for item in screenplay.elements if item.get("id") == edit.element_id),
        None,
    ) if screenplay else None
    if element is None or edit.original_text not in element.get("text", ""):
        raise HTTPException(status_code=409, detail="The script has changed since this proposal. Review the conflict before retrying.")
    snapshot = ScreenplayVersion(
        screenplay_id=screenplay.id,
        elements=json.loads(json.dumps(screenplay.elements)),
        title_page=screenplay.title_page,
        settings=screenplay.settings,
        label=f"Before feedback edit {edit.id}",
        source="manual",
        author_id=user.id,
    )
    db.add(snapshot)
    db.flush()
    updated = json.loads(json.dumps(screenplay.elements))
    target = next(item for item in updated if item.get("id") == edit.element_id)
    target["text"] = target["text"].replace(edit.original_text, edit.replacement_text, 1)
    screenplay.elements = updated
    edit.status = "approved"
    edit.snapshot_id = snapshot.id
    db.commit()
    return {"status": edit.status, "snapshot_id": snapshot.id}


@router.post("/api/v1/projects/{project_id}/feedback/analyse")
def analyse_feedback(
    project_id: int,
    body: FeedbackAnalyzeRequest,
    db: DbDep,
    user: CurrentUserDep,
):
    project = _owned_project(db, project_id, user)
    result = owner_feedback(project_id, db, user)
    comments = result["comments"]
    # Comments by the same invitation count as one source, regardless of thread replies.
    by_reviewer: dict[str, list[dict[str, Any]]] = {}
    for comment in comments:
        reviewer_name = str(comment.get("reviewer") or "unknown")
        by_reviewer.setdefault(reviewer_name, []).append(comment)
    categories: dict[str, int] = {}
    for comment in comments:
        categories[comment["category"]] = categories.get(comment["category"], 0) + 1
    summary: dict[str, Any] = {
        "manual": {
            "comment_count": len(comments),
            "reviewer_count": len(by_reviewer),
            "counts_by_category": categories,
            "assessments": len(result["assessments"]),
        },
        "feedback": [],
        "suggested_solutions": [],
        "conflicting_opinions": [],
        "possible_misunderstandings": [],
        "priority_options": [],
    }
    if body.use_ai:
        bible = db.query(StoryBibleVersion).filter(
            StoryBibleVersion.project_id == project.id,
        ).order_by(StoryBibleVersion.version.desc()).first()
        try:
            payload = {
                "project": {
                    "genre": project.genre,
                    "production_type": getattr(project.production_type, "value", project.production_type),
                    "expected_duration": project.expected_duration,
                    "production_scale": project.production_scale,
                },
                "approved_bible": bible.snapshot if bible else None,
                "comments": comments,
                "assessments": result["assessments"],
            }
            request = create_chat_request([
                {
                    "role": "system",
                    "content": (
                        "Analyze reviewer feedback neutrally. Independent evidence means distinct invitation IDs; "
                        "replies in a thread are not independent reviewers. Separate problems from reviewers' "
                        "optional fixes, identify conflicting opinions neutrally, and flag possible script "
                        "misunderstandings or bible contradictions as questions. Never apply or approve anything. "
                        "Return JSON with feedback, suggested_solutions, conflicting_opinions, "
                        "possible_misunderstandings, priority_options."
                    ),
                },
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=_json_default)},
            ], stream=False, temperature=0.2)
            from urllib.request import urlopen
            with urlopen(request, timeout=90) as response:
                parsed = json.loads(response_text(json.load(response)))
            if isinstance(parsed, dict):
                summary.update(parsed)
        except HTTPException as exc:
            if exc.status_code in {401, 403, 503, 502}:
                summary["ai_status"] = "unavailable"
                summary["ai_error"] = exc.detail
            else:
                raise
        except (OSError, ValueError, KeyError, TypeError) as exc:
            summary["ai_status"] = "unavailable"
            summary["ai_error"] = "Feedback analysis failed. Retry after checking provider settings."
    analysis = FeedbackAnalysis(project_id=project.id, summary=summary, is_ai=body.use_ai)
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return {"id": analysis.id, "is_ai": analysis.is_ai, "summary": summary, "created_at": analysis.created_at}
