import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from httpx import HTTPError
from pathlib import Path

from pydantic import BaseModel

from uuid import uuid4
from ollama import Client, ResponseError, chat
from asymptote import AsymptoteRenderError, render_problem

context = """You are a concise math tutor. A deterministic answer checker has already marked the student's answer incorrect; this verdict is authoritative. Never say or imply that the student's answer is correct, right, valid, or equivalent. Compare it with the supplied correct answer and derivation, and explain a likely mistake in 1-3 sentences. The student provided only a final answer, so do not claim to know steps they did not show. If the exact mistake cannot be inferred, say so and suggest one useful thing to recheck."""

from dataset import (
    get_question,
    get_subjects,
    get_levels
)

from evaluator import (
    check_answer,
    generate_feedback
)


app = FastAPI()
logger = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
OLLAMA_MODEL = "gemma4:e2b"

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def frontend():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=404, detail="Frontend not found.")
    return FileResponse(index_file)


# Temporary question storage
active_questions = {}


class AnswerRequest(BaseModel):
    session_id: str
    answer: str


@app.get("/api/subjects")
def subjects():
    return get_subjects()


@app.get("/api/health")
def service_health():
    try:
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

    active_questions[session_id] = {
        **question,
        "answered": False
    }

    # Do not send the solution or answer!
    return {
        "session_id": session_id,
        "problem": question["problem"],
        "problem_segments": problem_segments,
        "level": question["level"],
        "subject": question["subject"]
    }


@app.post("/api/answer")
def submit_answer(request: AnswerRequest):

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

    question["answered"] = True

    return feedback


app.mount("/", StaticFiles(directory=FRONTEND_DIR), name="frontend-assets")