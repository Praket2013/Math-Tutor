import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sqlite3

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from httpx import HTTPError
from pathlib import Path

from pydantic import BaseModel

from uuid import uuid4
from ollama import Client, ResponseError, chat
from .asymptote import AsymptoteRenderError, render_problem

# The model explains incorrect work; the deterministic checker remains the source of correctness.
context = """You are a concise math tutor. A deterministic answer checker has already marked the student's answer incorrect; this verdict is authoritative. Never say or imply that the student's answer is correct, right, valid, or equivalent. Compare it with the supplied correct answer and derivation, and explain a likely mistake in 1-3 sentences. The student provided only a final answer, so do not claim to know steps they did not show. If the exact mistake cannot be inferred, say so and suggest one useful thing to recheck."""

from .dataset import (
    get_question,
    get_subjects,
    get_levels
)

from .evaluator import (
    check_answer,
    generate_feedback
)


app = FastAPI()
logger = logging.getLogger(__name__)

# Serve the frontend from the sibling directory while keeping API routes on this app.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
OLLAMA_MODEL = "gemma4:e2b"
DATA_DIRECTORY = Path(
    os.environ.get("MATH_TUTOR_DATA_DIR", str(Path.home() / ".math-tutor"))
)
DATABASE_PATH = DATA_DIRECTORY / "math_tutor.sqlite3"
PASSWORD_HASH_ITERATIONS = 310_000
SESSION_LIFETIME = timedelta(days=30)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True
)


@contextmanager
def connect_database():
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    DATA_DIRECTORY.mkdir(parents=True, exist_ok=True)
    with connect_database() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_salt BLOB NOT NULL,
                password_hash BLOB NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS test_results (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                test_key TEXT NOT NULL,
                subject TEXT NOT NULL,
                level TEXT NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                completed_at TEXT NOT NULL,
                analysis TEXT NOT NULL,
                analysis_error TEXT NOT NULL,
                review_json TEXT NOT NULL,
                subject_stats_json TEXT NOT NULL,
                UNIQUE(user_id, test_key)
            );
            CREATE INDEX IF NOT EXISTS test_results_user_completed
                ON test_results(user_id, completed_at);
            """
        )


initialize_database()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ensure_review_segments(review):
    changed = False
    can_persist = True
    for item in review:
        for source_key, segments_key, error_key in (
            ("problem", "problem_segments", "diagram_error"),
            ("solution", "solution_segments", "solution_diagram_error")
        ):
            if segments_key in item or source_key not in item:
                continue

            changed = True
            try:
                item[segments_key] = render_problem(item[source_key])
            except AsymptoteRenderError as error:
                logger.warning(
                    "Could not render a saved test %s diagram: %s",
                    source_key,
                    error
                )
                item[segments_key] = [{
                    "type": "text",
                    "text": re.sub(
                        r"\[asy\].*?\[/asy\]",
                        "[Diagram could not be rendered.]",
                        item[source_key],
                        flags=re.IGNORECASE | re.DOTALL
                    )
                }]
                item[error_key] = str(error)
                can_persist = False

    return changed, can_persist


def issue_auth_token(user_id: int):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    created_at = utc_now()
    expires_at = (datetime.now(timezone.utc) + SESSION_LIFETIME).isoformat(
        timespec="seconds"
    )
    with connect_database() as connection:
        connection.execute(
            "DELETE FROM auth_sessions WHERE expires_at <= ?",
            (created_at,)
        )
        connection.execute(
            """
            INSERT INTO auth_sessions (token_hash, user_id, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (token_hash, user_id, expires_at, created_at)
        )
    return token, expires_at


def set_auth_cookie(response: Response, request: Request, token: str):
    response.set_cookie(
        key="math_tutor_session",
        value=token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/"
    )


def require_current_user(request: Request):
    token = request.cookies.get("math_tutor_session")
    if not token:
        raise HTTPException(
            status_code=401,
            detail="Sign in to access your progress.",
        )

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with connect_database() as connection:
        user = connection.execute(
            """
            SELECT users.id, users.username, auth_sessions.token_hash
            FROM auth_sessions
            JOIN users ON users.id = auth_sessions.user_id
            WHERE auth_sessions.token_hash = ? AND auth_sessions.expires_at > ?
            """,
            (token_hash, utc_now())
        ).fetchone()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Your sign-in has expired. Please sign in again."
        )
    return dict(user)


@app.get("/")
def frontend():
    index_file = FRONTEND_DIR / "pages" / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=404, detail="Frontend not found.")
    return FileResponse(index_file)


# Questions are kept in process memory; restarting the server clears active sessions.
active_questions = {}


class AnswerRequest(BaseModel):
    session_id: str
    answer: str


class TestAnswerRequest(BaseModel):
    session_id: str
    answer: str


class TestAnalysisRequest(BaseModel):
    session_ids: list[str]


class CredentialsRequest(BaseModel):
    username: str
    password: str


@app.post("/api/auth/register")
def register(
    credentials: CredentialsRequest,
    request: Request,
    response: Response
):
    username = credentials.username.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,32}", username):
        raise HTTPException(
            status_code=400,
            detail="Username must be 3 to 32 letters, numbers, underscores, or hyphens."
        )
    if len(credentials.password) < 6 or len(credentials.password) > 256:
        raise HTTPException(
            status_code=400,
            detail="Password must be between 6 and 256 characters."
        )

    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        credentials.password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ITERATIONS
    )
    try:
        with connect_database() as connection:
            cursor = connection.execute(
                """
                INSERT INTO users (username, password_salt, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (username.lower(), salt, password_hash, utc_now())
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=409, detail="That username is already registered.") from error

    token, expires_at = issue_auth_token(user_id)
    set_auth_cookie(response, request, token)
    return {
        "username": username.lower(),
        "expires_at": expires_at
    }


@app.post("/api/auth/login")
def login(
    credentials: CredentialsRequest,
    request: Request,
    response: Response
):
    username = credentials.username.strip().lower()
    if (
        len(username) > 32
        or len(credentials.password) < 6
        or len(credentials.password) > 256
    ):
        raise HTTPException(status_code=401, detail="Username or password is incorrect.")
    with connect_database() as connection:
        user = connection.execute(
            """
            SELECT id, username, password_salt, password_hash
            FROM users WHERE username = ?
            """,
            (username,)
        ).fetchone()

    salt = user["password_salt"] if user else bytes(16)
    expected_hash = user["password_hash"] if user else bytes(32)
    supplied_hash = hashlib.pbkdf2_hmac(
        "sha256",
        credentials.password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ITERATIONS
    )
    if user is None or not hmac.compare_digest(supplied_hash, expected_hash):
        raise HTTPException(status_code=401, detail="Username or password is incorrect.")

    token, expires_at = issue_auth_token(user["id"])
    set_auth_cookie(response, request, token)
    return {
        "username": user["username"],
        "expires_at": expires_at
    }


@app.get("/api/auth/me")
def current_account(user: dict[str, Any] = Depends(require_current_user)):
    return {"username": user["username"]}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get("math_tutor_session")
    if token:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with connect_database() as connection:
            connection.execute(
                "DELETE FROM auth_sessions WHERE token_hash = ?",
                (token_hash,)
            )
    response.delete_cookie(
        key="math_tutor_session",
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/"
    )
    return {"logged_out": True}


@app.delete("/api/auth/account")
def delete_account(
    request: Request,
    response: Response,
    user: dict[str, Any] = Depends(require_current_user)
):
    with connect_database() as connection:
        cursor = connection.execute(
            "DELETE FROM users WHERE id = ?",
            (user["id"],)
        )
    response.delete_cookie(
        key="math_tutor_session",
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/"
    )
    return {"deleted": cursor.rowcount == 1}


@app.get("/api/subjects")
def subjects():
    return get_subjects()


@app.get("/api/health")
def service_health():
    try:
        # Report website and model readiness separately so the UI can show partial outages.
        models = Client(timeout=2.0).list().models
    except (HTTPError, ResponseError) as error:
        logger.warning("Ollama health check failed: %s", error)
        return {"website_available": True, "ai_available": False}

    ai_available = any(model.model == OLLAMA_MODEL for model in models)
    return {"website_available": True, "ai_available": ai_available}


@app.get("/api/levels")
def levels():
    return get_levels()


@app.get("/api/question")
def new_question(
    level: str = None,
    subject: str = None
):

    question = get_question(
        level=level,
        subject=subject
    )

    if question is None:
        raise HTTPException(
            status_code=404,
            detail="No matching questions found."
        )

    try:
        problem_segments = render_problem(question["problem"])
    except AsymptoteRenderError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    session_id = str(uuid4())

    # Keep the solution server-side; clients receive only the prompt and session identifier.
    active_questions[session_id] = {
        **question,
        "problem_segments": problem_segments,
        "answered": False,
        "test_answer": None
    }

    return {
        "session_id": session_id,
        "problem": question["problem"],
        "problem_segments": problem_segments,
        "level": question["level"],
        "subject": question["subject"]
    }


@app.post("/api/test-answer")
def submit_test_answer(
    request: TestAnswerRequest,
    _user: dict[str, Any] = Depends(require_current_user)
):
    question = active_questions.get(request.session_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question session not found.")
    if question["answered"]:
        raise HTTPException(status_code=400, detail="This question has already been answered.")
    if not request.answer.strip():
        raise HTTPException(status_code=400, detail="Enter an answer before submitting.")

    correct = check_answer(request.answer, question["answer"])
    question["test_answer"] = request.answer
    question["answered"] = True
    ensure_review_segments([question])
    return {
        "correct": correct,
        "correct_answer": question["answer"],
        "solution": question["solution"],
        "solution_segments": question["solution_segments"],
        "solution_diagram_error": question.get("solution_diagram_error")
    }


@app.post("/api/test-analysis")
def analyze_test(
    request: TestAnalysisRequest,
    user: dict[str, Any] = Depends(require_current_user)
):
    if not request.session_ids or len(request.session_ids) > 15:
        raise HTTPException(status_code=400, detail="A test must contain 1 to 15 questions.")
    if len(set(request.session_ids)) != len(request.session_ids):
        raise HTTPException(status_code=400, detail="Question sessions must be unique.")

    questions = []
    for session_id in request.session_ids:
        question = active_questions.get(session_id)
        if question is None:
            raise HTTPException(status_code=404, detail="Question session not found.")
        if not question["answered"] or question["test_answer"] is None:
            raise HTTPException(status_code=400, detail="Every test question must be answered.")
        questions.append(question)

    review = [
        {
            "problem": question["problem"],
            "problem_segments": question["problem_segments"],
            "student_answer": question["test_answer"],
            "correct_answer": question["answer"],
            "solution": question["solution"],
            "solution_segments": question["solution_segments"],
            "solution_diagram_error": question.get("solution_diagram_error"),
            "subject": question["subject"],
            "level": question["level"],
            "correct": check_answer(question["test_answer"], question["answer"])
        }
        for question in questions
    ]
    incorrect = [item for item in review if not item["correct"]]
    test_key = hashlib.sha256(
        ",".join(request.session_ids).encode("utf-8")
    ).hexdigest()

    with connect_database() as connection:
        saved = connection.execute(
            """
            SELECT id, subject, level, score, total, completed_at, analysis,
                   analysis_error, review_json, subject_stats_json
            FROM test_results WHERE user_id = ? AND test_key = ?
            """,
            (user["id"], test_key)
        ).fetchone()
    if saved is not None:
        saved_review = json.loads(saved["review_json"])
        review_changed, can_persist_review = ensure_review_segments(saved_review)
        if review_changed and can_persist_review:
            with connect_database() as connection:
                connection.execute(
                    "UPDATE test_results SET review_json = ? WHERE id = ?",
                    (json.dumps(saved_review), saved["id"])
                )
        return {
            "record_id": saved["id"],
            "saved": True,
            "subject": saved["subject"],
            "level": saved["level"],
            "score": saved["score"],
            "total": saved["total"],
            "completed_at": saved["completed_at"],
            "review": saved_review,
            "subject_stats": json.loads(saved["subject_stats_json"]),
            "analysis": saved["analysis"],
            "analysis_error": saved["analysis_error"]
        }

    if not incorrect:
        analysis = "Excellent work—you answered every question correctly. Keep practicing to maintain your progress."
        analysis_error = ""
    else:
        incorrect_details = "\n\n".join(
            (
                f"Question {index}:\n"
                f"Problem:\n{item['problem']}\n"
                f"Your answer:\n{item['student_answer']}\n"
                f"Correct answer:\n{item['correct_answer']}\n"
                f"Derivation:\n{item['solution']}"
            )
            for index, item in enumerate(incorrect, start=1)
        )
        try:
            response = chat(
                model=OLLAMA_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a concise, supportive math tutor. Analyze the incorrect "
                            "answers as a group and address the learner directly in "
                            "second person using 'you' and 'your.' Do not use third-person "
                            "phrasing such as 'the student,' 'he,' 'she,' 'they,' 'them,' or "
                            "'their' in the overview. The answer checker has determined the "
                            "answers are incorrect; do not contradict that. Use the supplied "
                            "correct answers and derivations to identify recurring conceptual "
                            "misunderstandings or skills to focus on. Do not claim to know "
                            "unshown work. Give specific, actionable study advice in a short "
                            "paragraph."
                        )
                    },
                    {
                        "role": "user",
                        "content": (
                            f"You got {len(questions) - len(incorrect)} out of "
                            f"{len(questions)} questions correct. Review my incorrect "
                            f"responses and identify the main areas for me to focus on:\n\n"
                            f"{incorrect_details}"
                        )
                    }
                ],
                think=False,
                options={"num_predict": 300, "temperature": 0}
            )
            analysis = response.message.content.strip()
            analysis_error = ""
            if not analysis:
                analysis_error = "The tutor returned an empty analysis."
        except (HTTPError, ResponseError) as error:
            logger.warning("Gemma test analysis failed: %s", error)
            analysis = ""
            analysis_error = "Personalized AI feedback is unavailable right now."

    subject_counts = {}
    for item in review:
        stats = subject_counts.setdefault(
            item["subject"],
            {"subject": item["subject"], "correct": 0, "total": 0}
        )
        stats["total"] += 1
        stats["correct"] += int(item["correct"])
    subject_stats = [
        {
            **stats,
            "percentage": round(stats["correct"] / stats["total"] * 100)
        }
        for stats in subject_counts.values()
    ]
    subjects_in_test = sorted(subject_counts)
    levels_in_test = sorted({item["level"] for item in review})
    subject_label = subjects_in_test[0] if len(subjects_in_test) == 1 else "Mixed subjects"
    level_label = levels_in_test[0] if len(levels_in_test) == 1 else "Mixed levels"
    completed_at = utc_now()
    score = len(questions) - len(incorrect)
    with connect_database() as connection:
        cursor = connection.execute(
            """
            INSERT INTO test_results (
                user_id, test_key, subject, level, score, total, completed_at,
                analysis, analysis_error, review_json, subject_stats_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user["id"],
                test_key,
                subject_label,
                level_label,
                score,
                len(questions),
                completed_at,
                analysis,
                analysis_error,
                json.dumps(review),
                json.dumps(subject_stats)
            )
        )
        record_id = cursor.lastrowid

    return {
        "record_id": record_id,
        "saved": True,
        "subject": subject_label,
        "level": level_label,
        "score": score,
        "total": len(questions),
        "completed_at": completed_at,
        "review": review,
        "subject_stats": subject_stats,
        "analysis": analysis,
        "analysis_error": analysis_error
    }


@app.get("/api/progress")
def get_progress(user: dict[str, Any] = Depends(require_current_user)):
    with connect_database() as connection:
        rows = connection.execute(
            """
            SELECT id, subject, level, score, total, completed_at, analysis,
                   analysis_error, review_json, subject_stats_json
            FROM test_results
            WHERE user_id = ?
            ORDER BY completed_at DESC, id DESC
            """,
            (user["id"],)
        ).fetchall()

    tests = []
    for row in rows:
        review = json.loads(row["review_json"])
        review_changed, can_persist_review = ensure_review_segments(review)
        if review_changed and can_persist_review:
            with connect_database() as connection:
                connection.execute(
                    "UPDATE test_results SET review_json = ? WHERE id = ?",
                    (json.dumps(review), row["id"])
                )
        tests.append({
            "id": row["id"],
            "subject": row["subject"],
            "level": row["level"],
            "score": row["score"],
            "total": row["total"],
            "completed_at": row["completed_at"],
            "percentage": round(row["score"] / row["total"] * 100)
            if row["total"]
            else 0,
            "analysis": row["analysis"],
            "analysis_error": row["analysis_error"],
            "review": review,
            "subject_stats": json.loads(row["subject_stats_json"])
        })
    return {"username": user["username"], "tests": tests}


@app.delete("/api/progress")
def reset_progress(user: dict[str, Any] = Depends(require_current_user)):
    with connect_database() as connection:
        cursor = connection.execute(
            "DELETE FROM test_results WHERE user_id = ?",
            (user["id"],)
        )
    return {"deleted": cursor.rowcount}


@app.post("/api/answer")
def submit_answer(request: AnswerRequest):
    # Resolve the session first to reject stale, unknown, or already-consumed requests.
    question = active_questions.get(
        request.session_id
    )

    if question is None:
        raise HTTPException(
            status_code=404,
            detail="Question session not found."
        )

    if question["answered"]:
        raise HTTPException(
            status_code=400,
            detail="This question has already been answered."
        )

    # The deterministic checker decides correctness; the model only explains wrong answers.
    correct = check_answer(
        request.answer,
        question["answer"]
    )

    incorrect_explanation = None
    if not correct:
        response = chat(
            model="gemma4:e2b",
            messages=[
                {"role": "system", "content": context},
                {
                    "role": "user",
                    "content": (
                        f"Problem:\n{question['problem']}\n\n"
                        f"Student's answer:\n{request.answer}\n\n"
                        f"Correct answer:\n{question['answer']}\n\n"
                        f"Derivation:\n{question['solution']}\n\n"
                        "Explain the likely mistake in the student's answer."
                    )
                }
            ],
            think=False,
            options={
                "num_predict": 128,
                "temperature": 0
            }
        )
        incorrect_explanation = response.message.content.strip()
        if not incorrect_explanation:
            raise HTTPException(
                status_code=503,
                detail="The tutor model returned an empty explanation."
            )

    feedback = generate_feedback(
        correct_answer=question["answer"],
        solution=question["solution"],
        is_correct=correct,
        incorrect_explanation=incorrect_explanation
    )

    # Mark the session only after feedback generation succeeds, allowing failed requests to retry.
    question["answered"] = True

    return feedback


app.mount(
    "/styles",
    StaticFiles(directory=FRONTEND_DIR / "styles"),
    name="frontend-styles"
)
app.mount(
    "/scripts",
    StaticFiles(directory=FRONTEND_DIR / "scripts"),
    name="frontend-scripts"
)
app.mount(
    "/assets",
    StaticFiles(directory=FRONTEND_DIR / "assets"),
    name="frontend-assets"
)
app.mount(
    "/",
    StaticFiles(directory=FRONTEND_DIR / "pages"),
    name="frontend-pages"
)