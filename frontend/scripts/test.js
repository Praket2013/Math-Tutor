window.MathJax = {
    tex: {
        inlineMath: [["$", "$"], ["\\(", "\\)"]],
        displayMath: [["$$", "$$"], ["\\[", "\\]"]],
        processEscapes: true
    },
    startup: { typeset: false }
};

if (window.location.protocol === "file:") {
    window.location.replace("http://127.0.0.1:8000/test.html");
}

const isLocalFrontend = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API = window.location.port === "8000"
    ? ""
    : isLocalFrontend
        ? `${window.location.protocol}//${window.location.hostname}:8000`
        : "";

const setupPanel = document.getElementById("setup-panel");
const questionPanel = document.getElementById("question-panel");
const resultsPanel = document.getElementById("results-panel");
const settingsForm = document.getElementById("test-settings");
const setupError = document.getElementById("setup-error");
const questionCounter = document.getElementById("question-counter");
const scoreCounter = document.getElementById("score-counter");
const progressTrack = document.querySelector(".progress-track");
const progressFill = document.getElementById("progress-fill");
const problemElement = document.getElementById("test-problem");
const answerInput = document.getElementById("test-answer");
const questionMessage = document.getElementById("question-message");
const submitButton = document.getElementById("submit-test-answer");
const continueButton = document.getElementById("continue-test");
const testAnalysis = document.getElementById("test-analysis");
const reviewContainer = document.getElementById("answer-review");
const resultSaveStatus = document.getElementById("result-save-status");
const diagramUrls = [];
const reviewDiagramUrls = [];
const queryParams = new URLSearchParams(window.location.search);
const isSkillCheck = queryParams.get("mode") === "skill-check";
const skillCheckSubject = queryParams.get("subject");

let testLength = 5;
let questionNumber = 0;
let correctCount = 0;
let currentSessionId = null;
let currentAnswerSubmitted = false;
let testSessionIds = [];
let testResults = [];
let currentProblem = "";
let currentProblemSegments = [];

async function fetchJson(url, options) {
    const requestOptions = { ...options };
    const headers = new Headers(requestOptions.headers || {});
    if (requestOptions.body && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
    }
    requestOptions.headers = headers;
    requestOptions.credentials = "include";
    const response = await fetch(API + url, requestOptions);
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.detail || `Request failed (${response.status}).`);
    }
    return data;
}

async function loadOptions() {
    try {
        await fetchJson("/api/auth/me");
        setupPanel.hidden = false;
        const [subjects, levels] = await Promise.all([
            fetchJson("/api/subjects"),
            fetchJson("/api/levels")
        ]);
        appendOptions(document.getElementById("test-subject"), subjects);
        appendOptions(document.getElementById("test-level"), levels);
        if (isSkillCheck) {
            const subjectSelect = document.getElementById("test-subject");
            const lengthSelect = document.getElementById("test-length");
            const beginButton = document.getElementById("begin-test");
            if (!skillCheckSubject || !subjects.includes(skillCheckSubject)) {
                setupError.textContent = "This skill check subject is unavailable.";
                setupError.hidden = false;
                beginButton.disabled = true;
                return;
            }
            subjectSelect.value = skillCheckSubject;
            subjectSelect.disabled = true;
            lengthSelect.value = "5";
            lengthSelect.disabled = true;
            document.getElementById("setup-title").textContent = "Targeted skill check";
            document.getElementById("page-title").textContent = "Start a skill check";
            document.getElementById("page-intro").textContent =
                `Answer five ${skillCheckSubject} questions, then review your results and next steps.`;
            beginButton.textContent = "Start skill check";
        }
    } catch (error) {
        if (error.message.includes("Sign in") || error.message.includes("expired")) {
            document.getElementById("auth-required").hidden = false;
            return;
        }
        setupPanel.hidden = false;
        setupError.textContent = "Could not load test settings: " + error.message;
        setupError.hidden = false;
        document.getElementById("begin-test").disabled = true;
    }
}

function appendOptions(select, values) {
    values.forEach(value => {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = value;
        select.appendChild(option);
    });
}

async function typesetMath(element) {
    if (!window.MathJax || typeof window.MathJax.typesetPromise !== "function") {
        return;
    }
    await window.MathJax.startup.promise;
    await window.MathJax.typesetPromise([element]);
}

function showError(message) {
    questionMessage.textContent = message;
    questionMessage.hidden = false;
}

async function renderProblem(data) {
    if (window.MathJax && typeof window.MathJax.typesetClear === "function") {
        window.MathJax.typesetClear([problemElement]);
    }
    diagramUrls.forEach(url => URL.revokeObjectURL(url));
    diagramUrls.length = 0;
    problemElement.replaceChildren();

    const segments = data.problem_segments || [{ type: "text", text: data.problem }];
    segments.forEach(segment => {
        if (segment.type === "text") {
            const text = document.createElement("span");
            text.textContent = segment.text;
            problemElement.appendChild(text);
        } else if (segment.type === "diagram") {
            const image = document.createElement("img");
            const url = URL.createObjectURL(
                new Blob([segment.svg], { type: "image/svg+xml" })
            );
            diagramUrls.push(url);
            image.className = "problem-diagram";
            image.alt = "Question diagram";
            image.src = url;
            problemElement.appendChild(image);
        }
    });
    await typesetMath(problemElement);
}

async function loadQuestion() {
    const params = new URLSearchParams();
    const subject = document.getElementById("test-subject").value;
    const level = document.getElementById("test-level").value;
    if (subject) params.set("subject", subject);
    if (level) params.set("level", level);

    continueButton.disabled = true;
    continueButton.textContent = "Loading...";
    try {
        const data = await fetchJson("/api/question?" + params.toString());
        currentSessionId = data.session_id;
        currentProblem = data.problem;
        currentProblemSegments = data.problem_segments || [
            { type: "text", text: data.problem }
        ];
        testSessionIds.push(currentSessionId);
        currentAnswerSubmitted = false;
        answerInput.value = "";
        answerInput.disabled = false;
        submitButton.disabled = false;
        submitButton.hidden = false;
        continueButton.hidden = true;
        questionMessage.textContent = "";
        questionMessage.hidden = true;
        questionNumber += 1;
        questionCounter.textContent = `Question ${questionNumber} of ${testLength}`;
        scoreCounter.textContent = `${correctCount} correct`;
        const percentComplete = Math.round(((questionNumber - 1) / testLength) * 100);
        progressFill.style.width = percentComplete + "%";
        progressTrack.setAttribute("aria-valuenow", String(percentComplete));
        await renderProblem(data);
    } catch (error) {
        showError("Could not load a question: " + error.message);
        continueButton.textContent = questionNumber === testLength ? "See results" : "Try next question";
        continueButton.hidden = false;
    } finally {
        continueButton.disabled = false;
    }
}

async function beginTest(event) {
    event.preventDefault();
    setupError.hidden = true;
    const button = document.getElementById("begin-test");
    button.disabled = true;
    testLength = isSkillCheck ? 5 : Number(document.getElementById("test-length").value);
    questionNumber = 0;
    correctCount = 0;
    testSessionIds = [];
    testResults = [];
    currentSessionId = null;
    currentAnswerSubmitted = false;
    setupPanel.hidden = true;
    questionPanel.hidden = false;
    document.getElementById("page-title").textContent = isSkillCheck
        ? `${skillCheckSubject} skill check`
        : "Your test";
    document.getElementById("page-intro").textContent = isSkillCheck
        ? "Answer five focused questions, then review your results and personalized feedback."
        : "Answer each question, then review your progress and personalized feedback.";
    await loadQuestion();
}

async function submitAnswer() {
    if (!currentSessionId || currentAnswerSubmitted) return;
    const answer = answerInput.value.trim();
    if (!answer) {
        showError("Enter an answer before continuing.");
        answerInput.focus();
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Checking...";
    questionMessage.textContent = "Checking your answer...";
    questionMessage.hidden = false;
    try {
        const data = await fetchJson("/api/test-answer", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: currentSessionId, answer })
        });
        currentAnswerSubmitted = true;
        testResults.push({
            problem: currentProblem,
            problem_segments: currentProblemSegments,
            student_answer: answer,
            correct_answer: data.correct_answer,
            solution: data.solution,
            solution_segments: data.solution_segments,
            solution_diagram_error: data.solution_diagram_error,
            correct: data.correct
        });
        if (data.correct) {
            correctCount += 1;
            showError("Correct! Continue when you're ready.");
        } else {
            showError("Not quite. Your answer will be included in the review at the end.");
        }
        answerInput.disabled = true;
        scoreCounter.textContent = `${correctCount} correct`;
        const percentComplete = Math.round((questionNumber / testLength) * 100);
        progressFill.style.width = percentComplete + "%";
        progressTrack.setAttribute("aria-valuenow", String(percentComplete));
        submitButton.hidden = true;
        continueButton.textContent =
            questionNumber === testLength ? "See results" : "Next question";
        continueButton.hidden = false;
    } catch (error) {
        showError("Could not check your answer: " + error.message);
        submitButton.disabled = false;
    } finally {
        submitButton.textContent = "Submit answer";
    }
}

async function finishTest() {
    questionPanel.hidden = true;
    resultsPanel.hidden = false;
    document.getElementById("page-title").textContent = isSkillCheck
        ? "Skill check complete"
        : "Test complete";
    document.getElementById("page-intro").textContent =
        "Here is your score and a review of the questions to revisit.";
    document.getElementById("results-title").textContent = isSkillCheck
        ? "Skill check complete"
        : "Your results";
    document.getElementById("results-eyebrow").textContent = isSkillCheck
        ? "SKILL CHECK COMPLETE"
        : "TEST COMPLETE";
    const percent = Math.round((correctCount / testLength) * 100);
    document.getElementById("results-score").textContent =
        `${correctCount} / ${testLength}`;
    document.getElementById("results-percent").textContent = `${percent}%`;
    document.getElementById("results-meter-fill").style.width = percent + "%";
    testAnalysis.textContent = "Reviewing your answers with the local Gemma tutor...";
    const initialReviewTypeset = renderReview(testResults);
    resultSaveStatus.textContent = "Saving your results to My Progress...";

    try {
        const data = await fetchJson("/api/test-analysis", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_ids: testSessionIds })
        });
        await initialReviewTypeset;
        testAnalysis.textContent = data.analysis_error || data.analysis;
        resultSaveStatus.textContent = "Results saved to My Progress.";
        resultSaveStatus.classList.remove("test-message-error");
        const reviewTypeset = renderReview(data.review);
        await Promise.all([
            reviewTypeset,
            typesetMath(testAnalysis).catch(error => {
                console.error("Could not format the test analysis.", error);
            })
        ]);
    } catch (error) {
        await initialReviewTypeset;
        testAnalysis.textContent = "Personalized analysis could not be generated.";
        resultSaveStatus.textContent =
            "Results could not be uploaded to My Progress: " + error.message;
        resultSaveStatus.classList.add("test-message-error");
    }
}

function appendReviewText(parent, label, value, className) {
    const paragraph = document.createElement("p");
    if (className) paragraph.className = className;
    paragraph.textContent = `${label}: ${value}`;
    parent.appendChild(paragraph);
}

function appendReviewSegments(parent, labelText, segments, fallbackText, diagramAlt) {
    const section = document.createElement("div");
    section.className = "review-problem";
    const label = document.createElement("strong");
    label.textContent = labelText;
    section.appendChild(label);

    const content = segments && segments.length
        ? segments
        : [{ type: "text", text: fallbackText }];
    content.forEach(segment => {
        if (segment.type === "text") {
            const text = document.createElement("span");
            text.textContent = segment.text;
            section.appendChild(text);
        } else if (segment.type === "diagram") {
            const image = document.createElement("img");
            const url = URL.createObjectURL(
                new Blob([segment.svg], { type: "image/svg+xml" })
            );
            reviewDiagramUrls.push(url);
            image.className = "problem-diagram";
            image.alt = diagramAlt;
            image.src = url;
            section.appendChild(image);
        }
    });
    parent.appendChild(section);
}

function renderReview(items) {
    if (window.MathJax && typeof window.MathJax.typesetClear === "function") {
        window.MathJax.typesetClear([reviewContainer]);
    }
    reviewDiagramUrls.forEach(url => URL.revokeObjectURL(url));
    reviewDiagramUrls.length = 0;
    reviewContainer.replaceChildren();
    items.forEach((item, index) => {
        const card = document.createElement("article");
        card.className = "review-item " + (item.correct ? "review-correct" : "review-incorrect");
        const heading = document.createElement("h4");
        heading.textContent = `Question ${index + 1} · ${item.correct ? "Correct" : "Review"}`;
        card.appendChild(heading);
        appendReviewSegments(
            card,
            "Problem: ",
            item.problem_segments,
            item.problem,
            "Question diagram"
        );
        if (item.diagram_error) {
            appendReviewText(card, "Diagram status", item.diagram_error, "diagram-error");
        }
        appendReviewText(card, "Your answer", item.student_answer);
        if (!item.correct) {
            appendReviewText(card, "Correct answer", item.correct_answer);
            if (item.solution_diagram_error) {
                appendReviewText(
                    card,
                    "Solution diagram status",
                    item.solution_diagram_error,
                    "diagram-error"
                );
            }
            appendReviewSegments(
                card,
                "Derivation: ",
                item.solution_segments,
                item.solution,
                "Solution diagram"
            );
        }
        reviewContainer.appendChild(card);
    });
    return typesetMath(reviewContainer).catch(error => {
        console.error("Could not format the question review.", error);
    });
}

async function continueTest() {
    if (!currentAnswerSubmitted) {
        if (!currentSessionId) {
            await loadQuestion();
            return;
        }
        showError("Submit your answer before continuing.");
        return;
    }
    if (questionNumber >= testLength) {
        progressFill.style.width = "100%";
        progressTrack.setAttribute("aria-valuenow", "100");
        await finishTest();
        return;
    }
    await loadQuestion();
}

settingsForm.addEventListener("submit", beginTest);
submitButton.addEventListener("click", submitAnswer);
continueButton.addEventListener("click", continueTest);
loadOptions();
