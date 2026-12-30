window.MathJax = {
    tex: {
        inlineMath: [["$", "$"], ["\\(", "\\)"]],
        displayMath: [["$$", "$$"], ["\\[", "\\]"]],
        processEscapes: true
    },
    startup: { typeset: false }
};

if (window.location.protocol === "file:") {
    window.location.replace("http://127.0.0.1:8000/progress.html");
}

const isLocalFrontend = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API = window.location.port === "8000"
    ? ""
    : isLocalFrontend
        ? `${window.location.protocol}//${window.location.hostname}:8000`
        : "";
const accountPanel = document.getElementById("account-panel");
const progressContent = document.getElementById("progress-content");
const accountMessage = document.getElementById("account-message");
const testHistory = document.getElementById("test-history");
const chartElement = document.getElementById("progress-chart");
const chartLegend = document.getElementById("chart-legend");
const skillRecommendations = document.getElementById("skill-recommendations");
const SVG_NS = "http://www.w3.org/2000/svg";
const CHART_COLORS = ["#8ca8ff", "#62d39d", "#f7b267", "#e879f9", "#67e8f9", "#f87171"];
const savedDiagramUrls = [];

async function requestJson(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (options.body && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(API + path, {
        ...options,
        credentials: "include",
        headers
    });
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.detail || `Request failed (${response.status}).`);
    }
    return data;
}

function showMessage(message, isError = true) {
    accountMessage.textContent = message;
    accountMessage.style.color = isError ? "#fecaca" : "#b6e6d1";
}

function showProgressMessage(message, isError = true) {
    const element = document.getElementById("progress-message");
    element.textContent = message;
    element.style.color = isError ? "#fecaca" : "#b6e6d1";
}

function setAuthenticated(username) {
    accountPanel.hidden = true;
    progressContent.hidden = false;
    document.getElementById("account-username").textContent = username;
}

function clearAuthentication() {
    progressContent.hidden = true;
    accountPanel.hidden = false;
}

async function loadProgress() {
    try {
        const account = await requestJson("/api/auth/me");
        const data = await requestJson("/api/progress");
        setAuthenticated(account.username);
        showProgressMessage("");
        renderProgress(data.tests);
    } catch (error) {
        if (error.message.includes("Sign in") || error.message.includes("expired")) {
            clearAuthentication();
            showMessage("Sign in to see progress saved to your account.");
            return;
        }
        accountPanel.hidden = true;
        progressContent.hidden = false;
        showProgressMessage("Could not load your progress: " + error.message);
    }
}

async function handleAuthentication(event, endpoint) {
    event.preventDefault();
    const form = event.currentTarget;
    const submit = form.querySelector('button[type="submit"]');
    const username = form.elements.username.value.trim();
    const password = form.elements.password.value;
    submit.disabled = true;
    showMessage("");

    try {
        const data = await requestJson(endpoint, {
            method: "POST",
            body: JSON.stringify({ username, password })
        });
        form.reset();
        await loadProgress();
        showMessage("You are signed in as " + data.username + ".", false);
    } catch (error) {
        showMessage(error.message);
    } finally {
        submit.disabled = false;
    }
}

function svgElement(name, attributes = {}) {
    const element = document.createElementNS(SVG_NS, name);
    Object.entries(attributes).forEach(([key, value]) => {
        element.setAttribute(key, String(value));
    });
    return element;
}

function drawChart(tests) {
    chartElement.replaceChildren();
    chartLegend.replaceChildren();
    if (tests.length === 0) {
        chartElement.textContent = "Complete a test to see your subject accuracy over time.";
        return;
    }

    const chronological = [...tests].reverse();
    const subjects = new Map();
    chronological.forEach((test, testIndex) => {
        test.subject_stats.forEach(stat => {
            if (!subjects.has(stat.subject)) subjects.set(stat.subject, []);
            subjects.get(stat.subject).push({
                testIndex,
                percentage: stat.percentage,
                date: test.completed_at
            });
        });
    });

    const width = 760;
    const height = 300;
    const margin = { top: 16, right: 20, bottom: 42, left: 48 };
    const plotWidth = width - margin.left - margin.right;
    const plotHeight = height - margin.top - margin.bottom;
    const xPosition = index => margin.left + (
        chronological.length < 2
            ? plotWidth / 2
            : index * plotWidth / (chronological.length - 1)
    );
    const yPosition = percentage =>
        margin.top + (100 - percentage) * plotHeight / 100;
    const svg = svgElement("svg", {
        viewBox: `0 0 ${width} ${height}`,
        role: "img",
        "aria-label": "Test accuracy over time, separated by subject"
    });

    [0, 25, 50, 75, 100].forEach(value => {
        const y = yPosition(value);
        svg.appendChild(svgElement("line", {
            x1: margin.left,
            y1: y,
            x2: width - margin.right,
            y2: y,
            class: "chart-grid-line"
        }));
        const label = svgElement("text", {
            x: margin.left - 10,
            y: y + 4,
            "text-anchor": "end",
            class: "chart-axis-label"
        });
        label.textContent = value + "%";
        svg.appendChild(label);
    });

    const dateIndexes = [...new Set([
        0,
        Math.floor((chronological.length - 1) / 2),
        chronological.length - 1
    ])];
    dateIndexes.forEach(index => {
        const label = svgElement("text", {
            x: xPosition(index),
            y: height - 12,
            "text-anchor": index === 0 ? "start" : index === chronological.length - 1 ? "end" : "middle",
            class: "chart-axis-label"
        });
        label.textContent = new Date(chronological[index].completed_at).toLocaleDateString();
        svg.appendChild(label);
    });

    [...subjects.entries()].forEach(([subject, points], index) => {
        const color = CHART_COLORS[index % CHART_COLORS.length];
        const coordinates = points.map(point =>
            `${xPosition(point.testIndex)},${yPosition(point.percentage)}`
        ).join(" ");
        svg.appendChild(svgElement("polyline", {
            points: coordinates,
            fill: "none",
            stroke: color,
            "stroke-width": 3,
            "stroke-linecap": "round",
            "stroke-linejoin": "round"
        }));

        points.forEach(point => {
            const circle = svgElement("circle", {
                cx: xPosition(point.testIndex),
                cy: yPosition(point.percentage),
                r: 5,
                fill: color
            });
            const title = svgElement("title");
            title.textContent =
                `${subject}: ${point.percentage}% on ${new Date(point.date).toLocaleString()}`;
            circle.appendChild(title);
            svg.appendChild(circle);
        });

        const legendItem = document.createElement("span");
        legendItem.className = "legend-item";
        const swatch = document.createElement("span");
        swatch.className = "legend-swatch";
        swatch.style.backgroundColor = color;
        swatch.setAttribute("aria-hidden", "true");
        legendItem.append(swatch, document.createTextNode(subject));
        chartLegend.appendChild(legendItem);
    });
    chartElement.appendChild(svg);
}

function appendAnswer(parent, label, value, className = "") {
    const paragraph = document.createElement("p");
    paragraph.className = "history-answer " + className;
    const strong = document.createElement("strong");
    strong.textContent = label + ": ";
    paragraph.append(strong, document.createTextNode(value || "—"));
    parent.appendChild(paragraph);
}

function appendProblem(parent, item) {
    appendSegmentedContent(
        parent,
        "Problem: ",
        item.problem_segments,
        item.problem,
        "Question diagram"
    );
}

function appendSegmentedContent(parent, labelText, segments, fallbackText, diagramAlt) {
    const content = document.createElement("div");
    content.className = "history-problem";
    const label = document.createElement("strong");
    label.textContent = labelText;
    content.appendChild(label);

    const items = segments && segments.length
        ? segments
        : [{ type: "text", text: fallbackText }];
    items.forEach(segment => {
        if (segment.type === "text") {
            const text = document.createElement("span");
            text.textContent = segment.text;
            content.appendChild(text);
        } else if (segment.type === "diagram") {
            const image = document.createElement("img");
            const url = URL.createObjectURL(
                new Blob([segment.svg], { type: "image/svg+xml" })
            );
            savedDiagramUrls.push(url);
            image.className = "problem-diagram";
            image.alt = diagramAlt;
            image.src = url;
            content.appendChild(image);
        }
    });
    parent.appendChild(content);
}

function renderHistory(tests) {
    savedDiagramUrls.forEach(url => URL.revokeObjectURL(url));
    savedDiagramUrls.length = 0;
    testHistory.replaceChildren();
    document.getElementById("empty-history").hidden = tests.length > 0;
    tests.forEach((test, index) => {
        const article = document.createElement("article");
        article.className = "history-item";
        const headingRow = document.createElement("div");
        headingRow.className = "history-item-heading";
        const heading = document.createElement("h3");
        heading.textContent = `Test ${tests.length - index} · ${test.subject}`;
        const score = document.createElement("span");
        score.className = "history-score";
        score.textContent = `${test.score}/${test.total} (${test.percentage}%)`;
        headingRow.append(heading, score);
        article.appendChild(headingRow);

        const date = document.createElement("p");
        date.className = "history-date";
        date.textContent = new Date(test.completed_at).toLocaleString();
        article.appendChild(date);

        const meta = document.createElement("p");
        meta.className = "history-meta";
        meta.textContent = `Difficulty: ${test.level}`;
        if (test.subject_stats.length > 1) {
            meta.textContent += " · " + test.subject_stats
                .map(stat => `${stat.subject}: ${stat.correct}/${stat.total}`)
                .join(" · ");
        }
        article.appendChild(meta);

        const overview = document.createElement("p");
        overview.className = "history-overview";
        overview.textContent = test.analysis_error || test.analysis ||
            "No personalized overview was generated for this test.";
        if (test.analysis_error) overview.classList.add("history-error");
        article.appendChild(overview);

        const details = document.createElement("details");
        details.className = "history-details";
        const summary = document.createElement("summary");
        summary.textContent = "Review answers";
        details.appendChild(summary);
        test.review.forEach((item, questionIndex) => {
            const group = document.createElement("div");
            group.className = "history-review-item";
            appendProblem(group, item);
            if (item.diagram_error) {
                appendAnswer(group, "Diagram status", item.diagram_error, "history-error");
            }
            appendAnswer(group, "Your answer", item.student_answer);
            if (!item.correct) {
                appendAnswer(group, "Correct answer", item.correct_answer);
                if (item.solution_diagram_error) {
                    appendAnswer(
                        group,
                        "Solution diagram status",
                        item.solution_diagram_error,
                        "history-error"
                    );
                }
                appendSegmentedContent(
                    group,
                    "Derivation: ",
                    item.solution_segments,
                    item.solution,
                    "Solution diagram"
                );
            }
            details.appendChild(group);
        });
        article.appendChild(details);
        testHistory.appendChild(article);
    });
}

function renderProgress(tests) {
    const totalQuestions = tests.reduce((sum, test) => sum + test.total, 0);
    const correctAnswers = tests.reduce((sum, test) => sum + test.score, 0);
    document.getElementById("test-count").textContent = String(tests.length);
    document.getElementById("overall-accuracy").textContent = totalQuestions
        ? Math.round(correctAnswers / totalQuestions * 100) + "%"
        : "—";
    document.getElementById("latest-score").textContent = tests.length
        ? `${tests[0].score}/${tests[0].total}`
        : "—";
    renderSkillRecommendations(tests);
    drawChart(tests);
    renderHistory(tests);
    if (window.MathJax && typeof window.MathJax.typesetPromise === "function") {
        window.MathJax.startup.promise
            .then(() => window.MathJax.typesetPromise([testHistory]))
            .catch(error => console.error("Could not format the saved math review.", error));
    }
}

function renderSkillRecommendations(tests) {
    const subjectTotals = new Map();
    tests.forEach(test => {
        (test.subject_stats || []).forEach(stat => {
            if (
                !stat.subject ||
                !Number.isFinite(stat.correct) ||
                !Number.isFinite(stat.total) ||
                stat.total <= 0
            ) {
                return;
            }
            const total = subjectTotals.get(stat.subject) || { correct: 0, total: 0 };
            total.correct += stat.correct;
            total.total += stat.total;
            subjectTotals.set(stat.subject, total);
        });
    });

    const rankedSubjects = [...subjectTotals.entries()]
        .map(([subject, total]) => ({
            subject,
            ...total,
            percentage: Math.round(total.correct / total.total * 100)
        }))
        .sort((left, right) =>
            left.percentage - right.percentage ||
            right.total - left.total ||
            left.subject.localeCompare(right.subject)
        )
        .slice(0, 3);

    skillRecommendations.replaceChildren();
    if (rankedSubjects.length === 0) {
        const note = document.createElement("p");
        note.className = "account-note";
        note.textContent = "Complete a test to get a personalized skill check recommendation.";
        const link = document.createElement("a");
        link.className = "secondary-button skill-check-link";
        link.href = "test.html";
        link.textContent = "Start a test";
        skillRecommendations.append(note, link);
        return;
    }

    rankedSubjects.forEach(item => {
        const card = document.createElement("article");
        card.className = "skill-recommendation";
        const heading = document.createElement("h3");
        heading.textContent = item.subject;
        const score = document.createElement("p");
        score.className = "skill-recommendation-score";
        score.textContent = `${item.percentage}% accuracy · ${item.correct}/${item.total} correct`;
        const link = document.createElement("a");
        link.className = "secondary-button skill-check-link";
        const params = new URLSearchParams({
            mode: "skill-check",
            subject: item.subject
        });
        link.href = `test.html?${params.toString()}`;
        link.textContent = "Start 5-question skill check";
        card.append(heading, score, link);
        skillRecommendations.appendChild(card);
    });
}

document.getElementById("login-form").addEventListener("submit", event =>
    handleAuthentication(event, "/api/auth/login")
);
document.getElementById("register-form").addEventListener("submit", event =>
    handleAuthentication(event, "/api/auth/register")
);
document.getElementById("sign-out").addEventListener("click", async () => {
    try {
        await requestJson("/api/auth/logout", { method: "POST" });
    } catch (error) {
        showMessage("Could not sign out cleanly: " + error.message);
    } finally {
        clearAuthentication();
    }
});

loadProgress();
