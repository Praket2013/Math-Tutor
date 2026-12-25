if (window.location.protocol === "file:") {
    window.location.replace("http://127.0.0.1:8000/settings.html");
}

const isLocalFrontend = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API = window.location.port === "8000"
    ? ""
    : isLocalFrontend
        ? `${window.location.protocol}//${window.location.hostname}:8000`
        : "";
const signinNotice = document.getElementById("account-actions-signin");
const statusMessage = document.getElementById("account-actions-status");
const resetButton = document.getElementById("reset-progress");
const deleteButton = document.getElementById("delete-account");
let currentUsername = "";

async function requestJson(path, options = {}) {
    const response = await fetch(API + path, {
        ...options,
        credentials: "include"
    });
    const data = await response.json();
    if (!response.ok) {
        const error = new Error(data.detail || `Request failed (${response.status}).`);
        error.status = response.status;
        throw error;
    }
    return data;
}

function showStatus(message, isError = false) {
    statusMessage.textContent = message;
    statusMessage.style.color = isError ? "#fecaca" : "#b6e6d1";
}

async function loadAccountActions() {
    try {
        const account = await requestJson("/api/auth/me");
        currentUsername = account.username;
        signinNotice.hidden = true;
        resetButton.disabled = false;
        deleteButton.disabled = false;
    } catch (error) {
        if (error.status === 401) {
            signinNotice.hidden = false;
            showStatus("Sign in on My Progress to use these account controls.", true);
            return;
        }
        showStatus(`Could not load account settings: ${error.message}`, true);
    }
}

resetButton.addEventListener("click", async () => {
    if (!currentUsername) {
        showStatus("Sign in on My Progress to reset your test history.", true);
        return;
    }

    if (!window.confirm(
        "Permanently delete all test results and history for this account? Your account will remain."
    )) {
        return;
    }

    resetButton.disabled = true;
    showStatus("Deleting saved test history...");
    try {
        const result = await requestJson("/api/progress", { method: "DELETE" });
        showStatus(
            `Deleted ${result.deleted} saved test${result.deleted === 1 ? "" : "s"}.`
        );
    } catch (error) {
        showStatus(`Could not reset test history: ${error.message}`, true);
    } finally {
        resetButton.disabled = false;
    }
});

deleteButton.addEventListener("click", async () => {
    if (!currentUsername) {
        showStatus("Sign in on My Progress to delete your account.", true);
        return;
    }

    if (!window.confirm(
        `Permanently delete the account "${currentUsername}" and all of its saved data?`
    )) {
        return;
    }

    const confirmation = window.prompt(
        `Type "${currentUsername}" to confirm account deletion.`
    );
    if (confirmation !== currentUsername) {
        showStatus("Account deletion cancelled because the username did not match.", true);
        return;
    }

    deleteButton.disabled = true;
    showStatus("Deleting account and saved data...");
    try {
        await requestJson("/api/auth/account", { method: "DELETE" });
        window.location.assign("progress.html");
    } catch (error) {
        showStatus(`Could not delete the account: ${error.message}`, true);
        deleteButton.disabled = false;
    }
});

loadAccountActions();
