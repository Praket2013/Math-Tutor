window.MathJax = {
    tex: {
        inlineMath: [["$", "$"], ["\\(", "\\)"]],
        displayMath: [["$$", "$$"], ["\\[", "\\]"]],
        processEscapes: true
    },
    startup: {
        // Dynamic problem and feedback content is typeset explicitly after insertion.
        typeset: false
    }
};

// A file:// page cannot make same-origin API requests, so send it to the local app server.
if (window.location.protocol === "file:") {
    window.location.replace("http://127.0.0.1:8000/");
}

// Use relative API URLs on the FastAPI origin; other local frontends target port 8000.
const isLocalFrontend = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API = window.location.port === "8000"
    ? ""
    : isLocalFrontend
        ? "http://127.0.0.1:8000"
        : "";

let sessionId = null;
let questionDiagramUrls = [];
const feedbackElement = document.getElementById("feedback");
const feedbackMessage = document.getElementById("feedback-message");
const feedbackSpinner = document.getElementById("feedback-spinner");
const questionLoading = document.getElementById("question-loading");
const serviceStatus = document.getElementById("service-status");
const serviceStatusLabel = document.getElementById("service-status-label");

function setServiceStatus(isOnline, label) {
    serviceStatus.classList.toggle("is-online", isOnline);
    serviceStatus.classList.toggle("is-offline", !isOnline);
    serviceStatusLabel.textContent = label;
}

async function updateServiceStatus() {
    try {
        const response = await fetch(API + "/api/health", { cache: "no-store" });
        if (!response.ok) {
            throw new Error("The website API is unavailable.");
        }

        const status = await response.json();
        if (status.website_available && status.ai_available) {
            setServiceStatus(true, "AI & site online");
        } else if (status.website_available) {
            setServiceStatus(false, "AI unavailable");
        } else {
            setServiceStatus(false, "Site unavailable");
        }
        return Boolean(status.website_available);
    } catch (error) {
        // The badge reports connectivity; connectToBackend retries during startup.
        setServiceStatus(false, "Site unavailable");
        return false;
    }
}

async function loadSubjects() {
    const response = await fetch(API + "/api/subjects");
    if (!response.ok) {
        throw new Error("Could not load subjects.");
    }

    const subjects = await response.json();
    const select = document.getElementById("subject");

    subjects.forEach(subject => {
        const option = document.createElement("option");
        option.value = subject;
        option.textContent = subject;
        select.appendChild(option);
    });
}

async function connectToBackend() {
        // Heartbeeat like how if your wifi turns off your webpage turns off except with the backend.
    while (true) {
        if (await updateServiceStatus()) {
            try {
                await loadSubjects();
                return;
            } catch (error) {
                console.error("Could not connect to the math tutor backend.", error);
                setServiceStatus(false, "Reconnecting...");
            }
        }

        await new Promise(resolve => window.setTimeout(resolve, 3000));
    }
}

async function typesetMath(element) {
    if (!window.MathJax || typeof window.MathJax.typesetPromise !== "function") {
        alert("Math formatting did not load. Check your internet connection and refresh.");
        return;
    }

    try {
        // Wait for MathJax initialization before typesetting newly added DOM content.
        await window.MathJax.startup.promise;
        await window.MathJax.typesetPromise([element]);
    } catch (error) {
        console.error("Could not format the math content.", error);
        alert("Could not format the math content. Please refresh and try again.");
    }
}

function setMathText(element, text) {
    if (window.MathJax && typeof window.MathJax.typesetClear === "function") {
        window.MathJax.typesetClear([element]);
    }
    element.textContent = text;
}

function setFeedback(text) {
    setMathText(feedbackMessage, text);
}

async function renderProblem(data) {
    const problem = document.getElementById("problem");
    if (window.MathJax && typeof window.MathJax.typesetClear === "function") {
        window.MathJax.typesetClear([problem]);
    }

    // Release diagram blob URLs from the previous question before creating new ones.
    questionDiagramUrls.forEach(url => URL.revokeObjectURL(url));
    questionDiagramUrls = [];
    problem.replaceChildren();

    // Older API responses may contain plain text instead of typed text/diagram segments.
    const segments = data.problem_segments || [
        { type: "text", text: data.problem }
    ];

    segments.forEach(segment => {
        if (segment.type === "text") {
            const text = document.createElement("span");
            text.textContent = segment.text;
            problem.appendChild(text);
            return;
        }

        if (segment.type === "diagram") {
            const image = document.createElement("img");
            const url = URL.createObjectURL(
                new Blob([segment.svg], { type: "image/svg+xml" })
            );
            questionDiagramUrls.push(url);
            image.className = "problem-diagram";
            image.alt = "Question diagram";
            image.src = url;
            problem.appendChild(image);
        }
    });

    await typesetMath(problem);
}

async function getQuestion() {
    const level = document.getElementById("level").value;
    const subject = document.getElementById("subject").value;
    const params = new URLSearchParams();
    const questionButtons = [
        document.getElementById("start-question"),
        document.getElementById("next-question")
    ];

    if (level) params.append("level", level);
    if (subject) params.append("subject", subject);

    questionLoading.hidden = false;
    questionLoading.setAttribute("aria-busy", "true");
    questionButtons.forEach(button => {
        button.disabled = true;
    });

    try {
        // Let the browser paint the loading state before waiting on a potentially slow API call.
        await new Promise(resolve => {
            requestAnimationFrame(() => requestAnimationFrame(resolve));
        });

        const response = await fetch(API + "/api/question?" + params);

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Could not load a question.");
        }

        const data = await response.json();
        sessionId = data.session_id;
        await renderProblem(data);

        document.getElementById("answer").value = "";
        setFeedback("");
    } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        alert("Could not load a question: " + message);
    } finally {
        questionLoading.hidden = true;
        questionLoading.setAttribute("aria-busy", "false");
        questionButtons.forEach(button => {
            button.disabled = false;
        });
    }
}

async function submitAnswer() {
    if (!sessionId) {
        setFeedback("Start a question first.");
        return;
    }

    const answer = document.getElementById("answer").value;
    if (!answer.trim()) {
        setFeedback("Enter your answer first.");
        return;
    }

    const submitButton = document.getElementById("submit-answer");
    submitButton.disabled = true;
    submitButton.textContent = "Checking...";

    try {
        // checking it becuase this is the easiest way :)
        setFeedback(
            "Checking your answer with the local tutor. This may take a few seconds."
        );
        feedbackElement.classList.add("loading");
        feedbackElement.setAttribute("aria-busy", "true");
        feedbackSpinner.hidden = false;
        feedbackElement.scrollIntoView({ behavior: "smooth", block: "nearest" });
        await new Promise(resolve => {
            requestAnimationFrame(() => requestAnimationFrame(resolve));
        });

        const response = await fetch(API + "/api/answer", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                session_id: sessionId,
                answer: answer
            })
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.detail || `Request failed (${response.status}).`);
        }

        let feedback = data.message + "\n\n";

        if (data.correct_answer) {
            feedback += "Correct answer: \\(" + data.correct_answer + "\\)\n\n";
        }

        feedback +=
            (data.status === "incorrect" ? "What may have gone wrong:\n" : "Explanation:\n") +
            data.explanation + "\n\n";

        if (data.possible_mistakes.length > 0) {
            feedback += "Possible mistakes:\n";
            data.possible_mistakes.forEach(mistake => {
                feedback += "• " + mistake + "\n";
            });
        }

        setFeedback(feedback);
        await typesetMath(feedbackMessage);
    } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        setFeedback("Could not submit your answer: " + message);
    } finally {
        feedbackElement.classList.remove("loading");
        feedbackElement.setAttribute("aria-busy", "false");
        feedbackSpinner.hidden = true;
        submitButton.disabled = false;
        submitButton.textContent = "Submit Answer";
    }
}

document.getElementById("start-question").addEventListener("click", getQuestion);
document.getElementById("submit-answer").addEventListener("click", submitAnswer);
document.getElementById("next-question").addEventListener("click", getQuestion);
document.getElementById("settings").addEventListener("click", () => {
    window.location.href = "settings.html";
});

connectToBackend();
// Refresh the badge independently of the one-time startup subject load.
window.setInterval(updateServiceStatus, 15000);
