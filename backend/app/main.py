import re
from contextlib import asynccontextmanager
from datetime import timezone
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import Application, Question, Role, User
from app.schemas import ApplicationCreate, ApplicationStatusUpdate, LoginRequest, RoleCreate
from app.security import create_access_token, decode_access_token, hash_password, verify_password


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not settings.mysql_user or not settings.mysql_password:
        raise RuntimeError("Set MYSQL_USER and MYSQL_PASSWORD in backend/.env before starting.")
    if len(settings.jwt_secret) < 32:
        raise RuntimeError("Set JWT_SECRET to a random value of at least 32 characters.")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        default_users = (
            ("Admin", "admin@hiringportal.com", "Admin@123", "admin"),
            ("Candidate", "candidate@hiringportal.com", "Candidate@123", "employee"),
        )
        for name, email, password, role in default_users:
            existing = db.scalar(select(User.id).where(func.lower(User.email) == email))
            if existing is None:
                db.add(User(
                    name=name,
                    email=email,
                    password_hash=hash_password(password),
                    role=role,
                ))
        db.commit()
    yield


app = FastAPI(
    title="Hiring Portal API",
    version="1.0.0",
    lifespan=lifespan,
    root_path="/api",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

bearer_scheme = HTTPBearer(auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]


def public_user(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "phone": user.phone,
        "linkedin": user.linkedin,
        "github": user.github,
    }


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHENTICATED", "message": "Log in to continue."},
        )
    try:
        claims = decode_access_token(credentials.credentials)
        user_id = int(claims["sub"])
    except (JWTError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHENTICATED", "message": "Your session expired. Log in again."},
        ) from None

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHENTICATED", "message": "Log in to continue."},
        )
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(user: User, role: str) -> None:
    if user.role != role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": "You do not have access to this."},
        )


def serialize_question(question: Question, include_answer: bool = True) -> dict:
    result = {
        "id": question.id,
        "text": question.text,
        "options": question.options,
    }
    if include_answer:
        result["correctIndex"] = question.correct_index
    return result


def serialize_role(role: Role, include_answers: bool = True) -> dict:
    return {
        "id": role.id,
        "title": role.title,
        "department": role.department,
        "description": role.description,
        "skills": role.skills,
        "questions": [serialize_question(question, include_answers) for question in role.questions],
    }


def calculate_resume_score(resume_text: str, skills: list[str]) -> tuple[int, list[str]]:
    matched = []
    haystack = f" {resume_text.lower()} "
    for skill in skills:
        escaped_skill = re.escape(skill.strip().lower())
        if not escaped_skill:
            continue
        pattern = rf"(^|[^a-z0-9+#]){escaped_skill}\d*($|[^a-z0-9+#])"
        if re.search(pattern, haystack):
            matched.append(skill)
    count = len(skills)
    return (percentage(len(matched), count), matched)


def combine_scores(quiz_score: int, resume_score: int) -> int:
    return quiz_score + resume_score


def percentage(part: int, total: int) -> int:
    return int(part * 100 / total + 0.5) if total else 0


def serialize_application(application: Application) -> dict:
    role = application.role
    matched_skills = application.matched_skills or []
    applied_at = application.applied_at
    if applied_at.tzinfo is None:
        applied_at = applied_at.replace(tzinfo=timezone.utc)
    return {
        "id": application.id,
        "userId": application.user_id,
        "roleId": application.role_id,
        "name": application.name,
        "email": application.email,
        "phone": application.phone,
        "linkedin": application.linkedin,
        "github": application.github,
        "resumeFileName": application.resume_file_name,
        "resumeScore": application.resume_score,
        "matchedSkills": matched_skills,
        "answers": application.answers,
        "quizScore": application.quiz_score,
        "correctCount": application.correct_count,
        "totalQuestions": application.total_questions,
        "status": application.status,
        "appliedAt": applied_at.isoformat(),
        "roleTitle": role.title if role else "Removed role",
        "missingSkills": [skill for skill in (role.skills if role else []) if skill not in matched_skills],
        "total": combine_scores(application.quiz_score, application.resume_score),
        "maxTotal": 200,
    }


@app.get("/health")
def health(db: DbSession):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": settings.mysql_database}


@app.post("/auth/login")
def login(payload: LoginRequest, db: DbSession):
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return {"token": create_access_token(user), "user": public_user(user)}


@app.get("/auth/profile")
def get_profile(user: CurrentUser):
    return public_user(user)


@app.get("/roles")
def get_roles(user: CurrentUser, db: DbSession):
    require_role(user, "admin")
    roles = db.scalars(select(Role).options(joinedload(Role.questions))).unique().all()
    counts = dict(
        db.execute(
            select(Application.role_id, func.count(Application.id)).group_by(Application.role_id)
        ).all()
    )
    return [
        {**serialize_role(role), "applicantCount": counts.get(role.id, 0)}
        for role in roles
    ]


@app.get("/roles/open")
def get_open_roles(user: CurrentUser, db: DbSession):
    roles = db.scalars(select(Role).options(joinedload(Role.questions))).unique().all()
    return [
        {
            "id": role.id,
            "title": role.title,
            "department": role.department,
            "description": role.description,
            "skills": role.skills,
            "questionCount": len(role.questions),
        }
        for role in roles
    ]


@app.get("/roles/{role_id}/test")
def get_role_for_test(role_id: int, user: CurrentUser, db: DbSession):
    require_role(user, "employee")
    role = db.scalar(
        select(Role).where(Role.id == role_id).options(joinedload(Role.questions))
    )
    if role is None:
        raise HTTPException(status_code=404, detail="This role is no longer open.")
    return serialize_role(role, include_answers=False)


@app.post("/roles")
def create_role(payload: RoleCreate, user: CurrentUser, db: DbSession):
    require_role(user, "admin")
    title = payload.title.strip()
    skills = [skill.strip() for skill in payload.skills if skill.strip()]
    if not title:
        raise HTTPException(status_code=400, detail="Add a role title.")
    if not skills:
        raise HTTPException(status_code=400, detail="Add at least one skill.")
    if not payload.questions:
        raise HTTPException(status_code=400, detail="Add at least one question.")

    question_data = []
    for index, question in enumerate(payload.questions, start=1):
        text_value = question.text.strip()
        options = []
        correct_index = -1
        for option_index, option in enumerate(question.options):
            cleaned_option = option.strip()
            if not cleaned_option:
                continue
            if option_index == question.correct_index:
                correct_index = len(options)
            options.append(cleaned_option)
        if not text_value:
            raise HTTPException(status_code=400, detail=f"Question {index} needs text.")
        if len(options) < 2:
            raise HTTPException(
                status_code=400, detail=f"Question {index} needs at least two options."
            )
        if correct_index < 0:
            raise HTTPException(
                status_code=400,
                detail=f"Question {index} needs a correct answer that is not blank.",
            )
        question_data.append(
            Question(text=text_value, options=options, correct_index=correct_index)
        )

    role = Role(
        title=title,
        department=payload.department.strip(),
        description=payload.description.strip(),
        skills=skills,
        questions=question_data,
    )
    db.add(role)
    db.commit()
    db.refresh(role)
    return serialize_role(role)


@app.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: int, user: CurrentUser, db: DbSession):
    require_role(user, "admin")
    role = db.get(Role, role_id)
    if role is not None:
        db.delete(role)
        db.commit()


@app.get("/applications/leaderboard")
def get_leaderboard(
    user: CurrentUser,
    db: DbSession,
    role_id: int | None = Query(default=None, alias="roleId"),
):
    require_role(user, "admin")
    statement = select(Application).options(
        joinedload(Application.role), joinedload(Application.user)
    )
    if role_id is not None:
        statement = statement.where(Application.role_id == role_id)
    applications = db.scalars(statement).all()
    applications.sort(
        key=lambda item: (
            -combine_scores(item.quiz_score, item.resume_score),
            -item.quiz_score,
            item.applied_at,
        )
    )
    return [
        {**serialize_application(application), "rank": rank}
        for rank, application in enumerate(applications, start=1)
    ]


@app.get("/applications/mine")
def get_my_applications(user: CurrentUser, db: DbSession):
    require_role(user, "employee")
    applications = db.scalars(
        select(Application)
        .where(Application.user_id == user.id)
        .options(joinedload(Application.role))
        .order_by(Application.applied_at.desc())
    ).all()
    return [serialize_application(application) for application in applications]


@app.post("/applications")
def submit_application(payload: ApplicationCreate, user: CurrentUser, db: DbSession):
    require_role(user, "employee")
    role = db.scalar(
        select(Role).where(Role.id == payload.role_id).options(joinedload(Role.questions))
    )
    if role is None:
        raise HTTPException(status_code=404, detail="This role is no longer open.")
    if db.scalar(
        select(Application.id).where(
            Application.user_id == user.id, Application.role_id == role.id
        )
    ):
        raise HTTPException(status_code=400, detail="You already applied for this role.")

    name = str(payload.profile.get("name", "")).strip()
    email = str(payload.profile.get("email", "")).strip()
    if not name or not email:
        raise HTTPException(status_code=400, detail="Add your name and email.")
    if any(str(question.id) not in payload.answers for question in role.questions):
        raise HTTPException(
            status_code=400, detail="Answer every question before submitting."
        )

    correct_count = sum(
        payload.answers[str(question.id)] == question.correct_index
        for question in role.questions
    )
    total_questions = len(role.questions)
    quiz_score = percentage(correct_count, total_questions)
    resume_score, matched_skills = calculate_resume_score(payload.resume_text, role.skills)
    application = Application(
        user_id=user.id,
        role_id=role.id,
        name=name,
        email=email,
        phone=str(payload.profile.get("phone", "")).strip(),
        linkedin=str(payload.profile.get("linkedin", "")).strip(),
        github=str(payload.profile.get("github", "")).strip(),
        resume_file_name=payload.resume_file_name or "resume",
        resume_score=resume_score,
        matched_skills=matched_skills,
        answers=payload.answers,
        quiz_score=quiz_score,
        correct_count=correct_count,
        total_questions=total_questions,
        status="pending",
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    application.role = role
    return serialize_application(application)


@app.patch("/applications/{application_id}/status")
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    user: CurrentUser,
    db: DbSession,
):
    require_role(user, "admin")
    if payload.status not in {"pending", "accepted", "rejected"}:
        raise HTTPException(status_code=400, detail="Unknown status.")
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="This application no longer exists.")
    application.status = payload.status
    db.commit()
    return {"id": application.id, "status": application.status}
