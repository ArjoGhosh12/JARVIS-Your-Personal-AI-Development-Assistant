
"use strict";

const $ = (id) => document.getElementById(id);

let accessKey = "";
let offset = 0;
let generation = 0;

const PAGE_SIZE = 30;


// ==========================================================
// API CLIENT
// ==========================================================

async function api(path) {

    const currentGeneration = generation;

    const response = await fetch(
        `/api/memory${path}`,
        {
            headers: {
                "X-Memory-Key": accessKey
            },
            cache: "no-store"
        }
    );

    if (currentGeneration !== generation) {
        throw new Error("Session changed.");
    }

    if (response.status === 401 ||
        response.status === 403) {

        lockDashboard();

        throw new Error(
            "Authentication failed.Try it with a valid Authentication Key."
        );
    }

    if (!response.ok) {

        throw new Error(
            `Memory API error: ${response.status}`
        );
    }

    const result = await response.json();

    if (currentGeneration !== generation) {
        throw new Error("Session changed.");
    }

    return result;
}


function status(message) {

    $("status").textContent = message;
}


function handleError(error) {

    status(error.message);
}


// ==========================================================
// SAFE DOM RENDERING
// ==========================================================

function createRecord(
    container,
    content,
    metadata = ""
) {

    const record = document.createElement("article");

    record.className = "record";

    const text = document.createElement("div");

    text.className = "record-content";

    text.textContent = String(content);

    record.appendChild(text);

    if (metadata) {

        const meta = document.createElement("div");

        meta.className = "record-meta";

        meta.textContent = metadata;

        record.appendChild(meta);
    }

    container.appendChild(record);

    return record;
}


// ==========================================================
// AUTHENTICATION
// ==========================================================

async function authenticate(event) {

    event.preventDefault();

    generation++;

    accessKey = $("access-key").value.trim();

    $("access-key").value = "";

    try {

        await api("/settings");

        $("login-panel").hidden = true;

        $("dashboard").hidden = false;

        status("Secure memory access established.");

        await Promise.allSettled([
            loadStatistics(),
            loadMemories()
        ]);

    } catch (error) {

        lockDashboard();

        handleError(error);
    }
}


function lockDashboard() {

    generation++;

    accessKey = "";

    offset = 0;

    $("access-key").value = "";

    $("search-query").value = "";

    $("include-conversations").checked = false;

    $("dashboard").hidden = true;

    $("login-panel").hidden = false;

    for (const id of [

        "memory-results",
        "preference-results",
        "session-results",
        "conversation-results",
        "privacy-results"

    ]) {

        $(id).replaceChildren();
    }

    for (const id of [

        "memory-count",
        "preference-count",
        "session-count",
        "embedding-count"

    ]) {

        $(id).textContent = "--";
    }

    document.querySelectorAll(".tab").forEach(tab => {
        tab.hidden = tab.id !== "memories";
    });

    document.querySelectorAll("[data-tab]").forEach(button => {
        button.classList.toggle(
            "active",
            button.dataset.tab === "memories"
        );
    });

    status("Memory dashboard locked.");
}


// ==========================================================
// STATISTICS
// ==========================================================

async function loadStatistics() {

    try {

        const result = await api("/statistics");

        const tables = result.tables || {};

        $("memory-count").textContent =
            tables.memories ?? "--";

        $("preference-count").textContent =
            tables.preferences ?? "--";

        $("session-count").textContent =
            tables.sessions ?? "--";

        $("embedding-count").textContent =
            tables.memory_embeddings ?? "--";

    } catch (error) {

        handleError(error);
    }
}


// ==========================================================
// MEMORY EXPLORER
// ==========================================================

async function loadMemories() {

    const query = $("search-query").value.trim();

    const endpoint = query
        ? `/search?query=${encodeURIComponent(query)}&limit=50`
        : `/memories?limit=${PAGE_SIZE}&offset=${offset}`;

    const result = await api(endpoint);

    const container = $("memory-results");

    container.replaceChildren();

    const memories = result.memories || [];

    for (const memory of memories) {

        const importance = Math.max(
            0,
            Math.min(
                100,
                Number(memory.importance || 0) * 100
            )
        );

        const record = createRecord(
            container,
            memory.content,
            [
                memory.memory_type,
                memory.project || "General",
                `Importance: ${importance.toFixed(0)}%`,
                memory.updated_at || ""
            ].join(" | ")
        );

        const track = document.createElement("div");

        track.className = "importance-track";

        const fill = document.createElement("div");

        fill.className = "importance-fill";

        fill.style.width = `${importance}%`;

        track.appendChild(fill);

        record.appendChild(track);
    }

    if (!memories.length) {

        createRecord(
            container,
            "No matching memories found."
        );
    }

    $("page-label").textContent = query
        ? `${memories.length} search results`
        : `Page ${Math.floor(offset / PAGE_SIZE) + 1}`;

    $("previous-page").disabled =
        Boolean(query) || offset === 0;

    $("next-page").disabled =
        Boolean(query) || memories.length < PAGE_SIZE;
}


// ==========================================================
// PREFERENCES
// ==========================================================

async function loadPreferences() {

    const result = await api("/preferences");

    const container = $("preference-results");

    container.replaceChildren();

    for (const preference of result.preferences || []) {

        const value =
            typeof preference.value === "string"
                ? preference.value
                : JSON.stringify(preference.value);

        createRecord(
            container,
            `${preference.key.replaceAll("_", " ")}: ${value}`,
            preference.category || "General"
        );
    }

    if (!container.children.length) {

        createRecord(
            container,
            "No preferences stored."
        );
    }
}


// ==========================================================
// CONVERSATION HISTORY
// ==========================================================

async function loadSessions() {

    const result = await api("/sessions");

    const container = $("session-results");

    container.replaceChildren();

    $("conversation-results").replaceChildren();

    for (const session of result.sessions || []) {

        const record = createRecord(
            container,
            session.title || "Assistant session",
            `${session.created_at} | ${session.message_count || 0} messages`
        );

        const button = document.createElement("button");

        button.textContent = "VIEW CONVERSATION";

        button.addEventListener("click", () => {

            loadConversation(session.id)
                .catch(handleError);
        });

        record.appendChild(button);
    }

    if (!container.children.length) {

        createRecord(
            container,
            "No recorded conversation sessions."
        );
    }
}


async function loadConversation(sessionId) {

    const result = await api(
        `/sessions/${encodeURIComponent(sessionId)}`
    );

    const container = $("conversation-results");

    container.replaceChildren();

    for (const message of result.messages || []) {

        createRecord(
            container,
            message.content,
            `${message.role.toUpperCase()} | ${message.created_at}`
        );
    }
}


// ==========================================================
// PRIVACY SETTINGS
// ==========================================================

async function loadPrivacy() {

    const result = await api("/settings");

    const container = $("privacy-results");

    container.replaceChildren();

    const labels = {

        memory_enabled: "Memory system",

        store_conversations: "Conversation recording",

        automatic_memory: "Automatic memory collection",

        conversation_retention_days: "Retention period",

        automatic_context_injection: "Automatic context injection",

        allow_external_memory_context: "External memory transmission",

        scheduler_enabled: "Memory scheduler"
    };

    for (const [key, label] of Object.entries(labels)) {

        const value = result[key];

        const display = typeof value === "boolean"
            ? (value ? "ENABLED" : "DISABLED")
            : String(value ?? "Unknown");

        createRecord(
            container,
            `${label}: ${display}`
        );
    }
}


// ==========================================================
// MEMORY EXPORT
// ==========================================================

async function exportMemory() {

    if (!window.confirm(
        "Export private assistant memory information?"
    )) {

        return;
    }

    const include = $("include-conversations").checked;

    const currentGeneration = generation;

    const response = await fetch(
        `/api/memory/export?include_conversations=${include}`,
        {
            headers: {
                "X-Memory-Key": accessKey
            },
            cache: "no-store"
        }
    );

    if (response.status === 401 ||
        response.status === 403) {

        lockDashboard();

        throw new Error("Authentication required.");
    }

    if (!response.ok) {

        throw new Error("Memory export failed.");
    }

    const blob = await response.blob();

    if (currentGeneration !== generation) {
        return;
    }

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;

    link.download = "orion_memory_export.json";

    document.body.appendChild(link);

    link.click();

    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);

    status("Memory export prepared.");
}


// ==========================================================
// EVENT HANDLERS
// ==========================================================

$("login-form").addEventListener(
    "submit",
    authenticate
);

$("logout").addEventListener(
    "click",
    lockDashboard
);

$("search-form").addEventListener(
    "submit",
    event => {

        event.preventDefault();

        offset = 0;

        loadMemories().catch(handleError);
    }
);

$("previous-page").addEventListener(
    "click",
    () => {

        offset = Math.max(0, offset - PAGE_SIZE);

        loadMemories().catch(handleError);
    }
);

$("next-page").addEventListener(
    "click",
    () => {

        offset += PAGE_SIZE;

        loadMemories().catch(handleError);
    }
);

$("export-memory").addEventListener(
    "click",
    () => exportMemory().catch(handleError)
);

document.querySelectorAll("[data-tab]").forEach(button => {

    button.addEventListener("click", async () => {

        const selected = button.dataset.tab;

        document.querySelectorAll(".tab").forEach(tab => {

            tab.hidden = tab.id !== selected;
        });

        document.querySelectorAll("[data-tab]").forEach(item => {

            item.classList.toggle(
                "active",
                item === button
            );
        });

        try {

            if (selected === "memories") {
                await loadMemories();
            }

            if (selected === "preferences") {
                await loadPreferences();
            }

            if (selected === "history") {
                await loadSessions();
            }

            if (selected === "privacy") {
                await loadPrivacy();
            }

        } catch (error) {

            handleError(error);
        }
    });
});
