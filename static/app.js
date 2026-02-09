// --- State ---
let currentTab = "results";
let hasSearched = false;

// --- Search ---
async function doSearch(event) {
    event.preventDefault();
    const query = document.getElementById("query").value.trim();
    const location = document.getElementById("location").value.trim();

    if (!query) return;

    const btn = document.getElementById("search-btn");
    const btnText = btn.querySelector(".btn-text");
    btn.disabled = true;
    btnText.textContent = "Searching\u2026";
    showStatus("Searching across job sources\u2026", "loading");
    document.getElementById("empty-state").classList.add("hidden");

    // Compact the hero after first search
    if (!hasSearched) {
        document.getElementById("hero-section").classList.add("compact");
        hasSearched = true;
    }

    try {
        const resp = await fetch("/api/search", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query, location }),
        });
        const data = await resp.json();

        if (!resp.ok) {
            showStatus(data.error || "Search failed", "error");
            return;
        }

        renderResults(data.results, "results");
        showSourceStatus(data.sources, data.total);
        document.getElementById("results-info").classList.remove("hidden");
    } catch (err) {
        showStatus("Network error: " + err.message, "error");
    } finally {
        btn.disabled = false;
        btnText.textContent = "Search Jobs";
    }
}

// --- Render Jobs ---
function renderResults(jobs, containerId) {
    const container = document.getElementById(containerId);
    container.innerHTML = "";

    if (jobs.length === 0) {
        const emptyId = containerId === "results" ? "empty-state" : "saved-empty";
        document.getElementById(emptyId).classList.remove("hidden");
        return;
    }

    const emptyId = containerId === "results" ? "empty-state" : "saved-empty";
    document.getElementById(emptyId).classList.add("hidden");

    jobs.forEach(function (job) {
        container.appendChild(renderJob(job));
    });
}

function renderJob(job) {
    const card = document.createElement("div");
    card.className = "job-card";
    card.dataset.id = job.id;

    // Truncate description
    const desc = job.description
        ? job.description.substring(0, 300) + (job.description.length > 300 ? "\u2026" : "")
        : "";

    // Format salary
    let salaryTag = "";
    if (job.salary_min && job.salary_max) {
        const fmt = function (n) {
            return "$" + Math.round(n / 1000) + "k";
        };
        salaryTag =
            '<span class="meta-tag salary">' + fmt(job.salary_min) + " \u2013 " + fmt(job.salary_max) + "</span>";
    } else if (job.salary_min) {
        salaryTag = '<span class="meta-tag salary">$' + Math.round(job.salary_min / 1000) + "k+</span>";
    }

    // Format date
    let dateTag = "";
    if (job.date_posted && job.date_posted !== "None") {
        dateTag = '<span class="meta-tag">' + job.date_posted + "</span>";
    }

    card.innerHTML =
        '<div class="job-card-header">' +
        "  <div>" +
        '    <a class="job-card-title" href="' + escapeHtml(job.url) + '" target="_blank" rel="noopener">' +
             escapeHtml(job.title) +
        "    </a>" +
        '    <div class="job-card-company">' + escapeHtml(job.company) + " \u00b7 " + escapeHtml(job.location) + "</div>" +
        "  </div>" +
        '  <div class="job-card-actions">' +
        '    <button class="btn-icon' + (job.is_saved ? " saved" : "") + '" onclick="toggleSave(\'' + job.id + '\', this)" title="Save">' +
             (job.is_saved ? "\u2605" : "\u2606") +
        "    </button>" +
        "  </div>" +
        "</div>" +
        '<div class="job-card-meta">' +
        '  <span class="meta-tag source">' + escapeHtml(job.source) + "</span>" +
           (job.job_type ? '<span class="meta-tag">' + escapeHtml(job.job_type) + "</span>" : "") +
           (job.experience_level ? '<span class="meta-tag">' + escapeHtml(job.experience_level) + "</span>" : "") +
           salaryTag +
           dateTag +
        "</div>" +
        (desc ? '<div class="job-card-desc">' + escapeHtml(desc) + "</div>" : "");

    return card;
}

// --- Save Toggle ---
async function toggleSave(jobId, btn) {
    try {
        const resp = await fetch("/api/job/" + jobId + "/save", { method: "POST" });
        const data = await resp.json();
        if (data.ok) {
            btn.classList.toggle("saved", data.is_saved);
            btn.textContent = data.is_saved ? "\u2605" : "\u2606";
            updateSavedCount();
        }
    } catch (err) {
        console.error("Save failed:", err);
    }
}

// --- Tabs ---
function switchTab(tab) {
    currentTab = tab;
    document.querySelectorAll(".tab").forEach(function (t) {
        t.classList.toggle("active", t.dataset.tab === tab);
    });
    document.getElementById("results-container").classList.toggle("hidden", tab !== "results");
    document.getElementById("saved-container").classList.toggle("hidden", tab !== "saved");

    if (tab === "saved") {
        loadSaved();
    }
}

async function loadSaved() {
    try {
        const resp = await fetch("/api/saved");
        const data = await resp.json();
        renderResults(data.results, "saved-results");
        updateSavedCountDisplay(data.total);
    } catch (err) {
        console.error("Load saved failed:", err);
    }
}

// --- Saved Count Badge ---
async function updateSavedCount() {
    try {
        const resp = await fetch("/api/saved");
        const data = await resp.json();
        updateSavedCountDisplay(data.total);
    } catch (err) {
        // Silently fail
    }
}

function updateSavedCountDisplay(count) {
    const badge = document.getElementById("saved-count");
    if (count > 0) {
        badge.textContent = count;
        badge.classList.remove("hidden");
    } else {
        badge.classList.add("hidden");
    }
}

// --- Status ---
function showStatus(message, type) {
    const el = document.getElementById("status");
    el.textContent = message;
    el.className = "status " + type;
    el.classList.remove("hidden");
}

function showSourceStatus(sources, total) {
    const parts = sources.map(function (s) {
        if (s.status === "ok") return s.name + ": " + s.count + " jobs";
        return s.name + ": error";
    });
    var info = document.getElementById("results-info");
    info.textContent = total + " results from " + sources.length + " source(s) \u2014 " + parts.join(", ");
    showStatus("Found " + total + " jobs", "success");

    // Auto-hide success status after 3s
    setTimeout(function () {
        var el = document.getElementById("status");
        if (el.classList.contains("success")) {
            el.classList.add("hidden");
        }
    }, 3000);
}

// --- Utilities ---
function escapeHtml(text) {
    if (!text) return "";
    var el = document.createElement("span");
    el.textContent = text;
    return el.innerHTML;
}

// --- Init ---
document.addEventListener("DOMContentLoaded", function () {
    updateSavedCount();
});
