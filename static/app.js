// --- State ---
var currentTab = "results";
var hasSearched = false;
var selectedJobId = null;
var notesTimer = null;
var allJobs = [];
var currentPage = 1;
var totalPages = 1;
var historyOpen = false;
var newJobIds = new Set();

// --- Search ---
async function doSearch(event) {
    event.preventDefault();
    var query = document.getElementById("query").value.trim();
    var location = document.getElementById("location").value.trim();

    if (!query) return;

    var btn = document.getElementById("search-btn");
    var btnText = btn.querySelector(".btn-text");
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
        var resp = await fetch("/api/search", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query: query, location: location }),
        });
        var data = await resp.json();

        if (!resp.ok) {
            showStatus(data.error || "Search failed", "error");
            return;
        }

        showSourceStatus(data.sources, data.total);
        document.getElementById("results-info").classList.remove("hidden");

        // Load page 1 of results via the paginated endpoint
        currentPage = 1;
        await loadPage(1);
    } catch (err) {
        showStatus("Network error: " + err.message, "error");
    } finally {
        btn.disabled = false;
        btnText.textContent = "Search Jobs";
    }
}

// --- Render Compact Job Cards (left pane) ---
function renderResults(jobs, containerId) {
    var container = document.getElementById(containerId);
    container.innerHTML = "";

    if (jobs.length === 0) {
        var emptyId = containerId === "results" ? "empty-state" : "saved-empty";
        document.getElementById(emptyId).classList.remove("hidden");
        return;
    }

    var emptyId = containerId === "results" ? "empty-state" : "saved-empty";
    document.getElementById(emptyId).classList.add("hidden");

    jobs.forEach(function (job) {
        container.appendChild(renderJob(job));
    });
}

function renderJob(job) {
    var card = document.createElement("div");
    card.className = "job-card" + (job.id === selectedJobId ? " active" : "");
    card.dataset.id = job.id;
    card.onclick = function (e) {
        e.preventDefault();
        selectJob(job.id);
    };

    // Format salary
    var salaryTag = "";
    if (job.salary_min && job.salary_max) {
        var fmt = function (n) { return "$" + Math.round(n / 1000) + "k"; };
        salaryTag = '<span class="meta-tag salary">' + fmt(job.salary_min) + " \u2013 " + fmt(job.salary_max) + "</span>";
    } else if (job.salary_min) {
        salaryTag = '<span class="meta-tag salary">$' + Math.round(job.salary_min / 1000) + "k+</span>";
    }

    // Work arrangement badge (remote/hybrid/onsite)
    var arrangementTag = "";
    if (job.job_type && job.job_type !== "None") {
        var arrClass = "arrangement";
        var jt = job.job_type.toLowerCase();
        if (jt === "remote") arrClass += " arr-remote";
        else if (jt === "hybrid") arrClass += " arr-hybrid";
        else if (jt === "onsite") arrClass += " arr-onsite";
        arrangementTag = '<span class="meta-tag ' + arrClass + '">' + escapeHtml(job.job_type) + "</span>";
    }

    // Experience level
    var levelTag = "";
    if (job.experience_level && job.experience_level !== "None") {
        levelTag = '<span class="meta-tag level">' + escapeHtml(job.experience_level) + "</span>";
    }

    // Industry tag
    var industryTag = "";
    if (job.industry_tag && job.industry_tag !== "other" && job.industry_tag !== "None") {
        industryTag = '<span class="meta-tag industry">' + escapeHtml(job.industry_tag.replace(/_/g, " ")) + "</span>";
    }

    // Score indicator
    var scoreHtml = "";
    if (job.relevance_score !== null && job.relevance_score !== undefined) {
        var scoreClass = getScoreClass(job.relevance_score);
        scoreHtml = '<div class="card-score ' + scoreClass + '">' + job.relevance_score + "</div>";
    }

    // NEW badge for recently discovered jobs
    var newBadge = "";
    if (newJobIds.has(job.id)) {
        newBadge = '<span class="new-badge">NEW</span>';
    }

    card.innerHTML =
        '<div class="job-card-header">' +
        "  <div>" +
        '    <div class="job-card-title">' + newBadge + escapeHtml(job.title) + "</div>" +
        '    <div class="job-card-company">' + escapeHtml(job.company) + " \u00b7 " + escapeHtml(job.location) + "</div>" +
        "  </div>" +
           scoreHtml +
        "</div>" +
        '<div class="job-card-meta">' +
        '  <span class="meta-tag source">' + escapeHtml(job.source) + "</span>" +
           arrangementTag +
           levelTag +
           industryTag +
           salaryTag +
        "</div>";

    return card;
}

// --- Select Job & Show Detail ---
async function selectJob(jobId) {
    selectedJobId = jobId;

    // Highlight active card
    document.querySelectorAll(".job-card").forEach(function (c) {
        c.classList.toggle("active", c.dataset.id === jobId);
    });

    // Open mobile overlay if needed
    if (window.innerWidth <= 768) {
        document.getElementById("job-detail-pane").classList.add("open");
        document.getElementById("detail-backdrop").classList.add("visible");
        document.getElementById("detail-backdrop").classList.remove("hidden");
    }

    // Fetch full detail
    try {
        var resp = await fetch("/api/job/" + jobId);
        if (!resp.ok) {
            console.error("Failed to load job detail");
            return;
        }
        var job = await resp.json();
        renderDetail(job);
    } catch (err) {
        console.error("Detail fetch error:", err);
    }
}

function renderDetail(job) {
    var container = document.getElementById("detail-content");

    // Format salary
    var salaryText = "";
    if (job.salary_min && job.salary_max) {
        var fmt = function (n) { return "$" + Math.round(n / 1000) + "k"; };
        salaryText = fmt(job.salary_min) + " \u2013 " + fmt(job.salary_max);
    } else if (job.salary_min) {
        salaryText = "$" + Math.round(job.salary_min / 1000) + "k+";
    }

    // Build meta tags
    var metaTags = '<span class="meta-tag source">' + escapeHtml(job.source) + "</span>";
    if (job.relevance_score !== null && job.relevance_score !== undefined) {
        var detailScoreClass = getScoreClass(job.relevance_score);
        metaTags += '<span class="meta-tag ' + detailScoreClass + '">Score: ' + job.relevance_score + "</span>";
    }
    if (job.job_type && job.job_type !== "None") {
        var detailArrClass = "arrangement";
        var djt = job.job_type.toLowerCase();
        if (djt === "remote") detailArrClass += " arr-remote";
        else if (djt === "hybrid") detailArrClass += " arr-hybrid";
        else if (djt === "onsite") detailArrClass += " arr-onsite";
        metaTags += '<span class="meta-tag ' + detailArrClass + '">' + escapeHtml(job.job_type) + "</span>";
    }
    if (job.experience_level && job.experience_level !== "None") {
        metaTags += '<span class="meta-tag level">' + escapeHtml(job.experience_level) + "</span>";
    }
    if (job.industry_tag && job.industry_tag !== "None" && job.industry_tag !== "unknown" && job.industry_tag !== "other") {
        metaTags += '<span class="meta-tag industry">' + escapeHtml(job.industry_tag.replace(/_/g, " ")) + "</span>";
    }
    if (salaryText) metaTags += '<span class="meta-tag salary">' + salaryText + "</span>";
    if (job.date_posted && job.date_posted !== "None") metaTags += '<span class="meta-tag">' + escapeHtml(job.date_posted) + "</span>";

    // Description cleanup
    var desc = job.description || "No description available.";

    // Timestamps
    var timestamps = "";
    if (job.first_seen || job.last_seen) {
        timestamps = '<div class="detail-timestamps">';
        if (job.first_seen) {
            timestamps += '<div class="detail-timestamp"><strong>First seen:</strong> ' + escapeHtml(job.first_seen) + "</div>";
        }
        if (job.last_seen) {
            timestamps += '<div class="detail-timestamp"><strong>Last seen:</strong> ' + escapeHtml(job.last_seen) + "</div>";
        }
        timestamps += "</div>";
    }

    container.innerHTML =
        // Mobile close button
        '<button class="detail-close-mobile" onclick="closeDetailMobile()">' +
        '  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>' +
        "  Back to list" +
        "</button>" +

        // Header
        '<div class="detail-header">' +
        '  <h2 class="detail-title">' + escapeHtml(job.title) + "</h2>" +
        '  <div class="detail-company">' + escapeHtml(job.company) + "</div>" +
        '  <div class="detail-location">' + escapeHtml(job.location) + "</div>" +
        "</div>" +

        // Actions row
        '<div class="detail-actions">' +
        '  <button class="btn-action' + (job.is_saved ? " active" : "") + '" id="detail-save-btn" onclick="detailToggleSave(\'' + job.id + '\')">' +
             (job.is_saved ? "\u2605 Saved" : "\u2606 Save") +
        "  </button>" +
        '  <button class="btn-action' + (job.is_applied ? " active" : "") + '" id="detail-apply-btn" onclick="detailToggleApply(\'' + job.id + '\')">' +
             (job.is_applied ? "\u2713 Applied" : "Mark Applied") +
        "  </button>" +
        '  <a class="btn-action btn-action-external" href="' + escapeHtml(job.url) + '" target="_blank" rel="noopener">' +
        '    Open Original' +
        '    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>' +
        "  </a>" +
        "</div>" +

        // Meta tags
        '<div class="detail-meta">' + metaTags + "</div>" +

        // Description
        '<div class="detail-description">' +
        '  <div class="detail-description-label">Description</div>' +
        '  <div class="detail-description-body">' + escapeHtml(desc) + "</div>" +
        "</div>" +

        // Notes
        '<div class="detail-notes">' +
        '  <div class="detail-notes-label">Your Notes</div>' +
        '  <textarea class="detail-notes-area" id="detail-notes-area" placeholder="Add private notes about this job\u2026" oninput="onNotesInput(\'' + job.id + '\')">' + escapeHtml(job.notes || "") + "</textarea>" +
        '  <div class="detail-notes-status" id="detail-notes-status"></div>' +
        "</div>" +

        // Timestamps
        timestamps;
}

// --- Detail Actions ---
async function detailToggleSave(jobId) {
    try {
        var resp = await fetch("/api/job/" + jobId + "/save", { method: "POST" });
        var data = await resp.json();
        if (data.ok) {
            var btn = document.getElementById("detail-save-btn");
            btn.classList.toggle("active", data.is_saved);
            btn.textContent = data.is_saved ? "\u2605 Saved" : "\u2606 Save";
            updateSavedCount();
        }
    } catch (err) {
        console.error("Save failed:", err);
    }
}

async function detailToggleApply(jobId) {
    try {
        var resp = await fetch("/api/job/" + jobId + "/apply", { method: "POST" });
        var data = await resp.json();
        if (data.ok) {
            var btn = document.getElementById("detail-apply-btn");
            btn.classList.toggle("active", data.is_applied);
            btn.textContent = data.is_applied ? "\u2713 Applied" : "Mark Applied";
        }
    } catch (err) {
        console.error("Apply failed:", err);
    }
}

// --- Notes Auto-Save ---
function onNotesInput(jobId) {
    var statusEl = document.getElementById("detail-notes-status");
    statusEl.textContent = "Typing\u2026";
    statusEl.classList.remove("saved");

    if (notesTimer) clearTimeout(notesTimer);
    notesTimer = setTimeout(function () {
        saveNotes(jobId);
    }, 800);
}

async function saveNotes(jobId) {
    var area = document.getElementById("detail-notes-area");
    var statusEl = document.getElementById("detail-notes-status");
    if (!area) return;

    try {
        var resp = await fetch("/api/job/" + jobId + "/notes", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ notes: area.value }),
        });
        var data = await resp.json();
        if (data.ok) {
            statusEl.textContent = "Saved";
            statusEl.classList.add("saved");
            setTimeout(function () {
                if (statusEl.textContent === "Saved") {
                    statusEl.textContent = "";
                    statusEl.classList.remove("saved");
                }
            }, 2000);
        }
    } catch (err) {
        statusEl.textContent = "Save failed";
        statusEl.classList.remove("saved");
    }
}

// --- Mobile Detail Overlay ---
function closeDetailMobile() {
    document.getElementById("job-detail-pane").classList.remove("open");
    document.getElementById("detail-backdrop").classList.remove("visible");
    document.getElementById("detail-backdrop").classList.add("hidden");
}

// --- Tabs ---
function switchTab(tab) {
    currentTab = tab;
    document.querySelectorAll(".tab").forEach(function (t) {
        t.classList.toggle("active", t.dataset.tab === tab);
    });
    document.getElementById("results-container").classList.toggle("hidden", tab !== "results");
    document.getElementById("saved-container").classList.toggle("hidden", tab !== "saved");
    document.getElementById("whats-new-container").classList.toggle("hidden", tab !== "whats-new");

    // Reset detail panel when switching tabs
    selectedJobId = null;
    document.getElementById("detail-content").innerHTML =
        '<div id="detail-empty" class="detail-empty">' +
        '  <div class="detail-empty-icon">' +
        '    <svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="0.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>' +
        "  </div>" +
        '  <p class="detail-empty-title">Select a job</p>' +
        '  <p class="detail-empty-desc">Click any listing on the left to see full details here.</p>' +
        "</div>";

    if (tab === "saved") {
        loadSaved();
    } else if (tab === "whats-new") {
        loadWhatsNew();
    }
}

async function loadSaved() {
    try {
        var resp = await fetch("/api/saved");
        var data = await resp.json();
        renderResults(data.results, "saved-results");
        updateSavedCountDisplay(data.total);
        // Show/hide export button
        var header = document.getElementById("saved-header");
        if (data.total > 0) {
            header.classList.remove("hidden");
        } else {
            header.classList.add("hidden");
        }
    } catch (err) {
        console.error("Load saved failed:", err);
    }
}

// --- Saved Count Badge ---
async function updateSavedCount() {
    try {
        var resp = await fetch("/api/saved");
        var data = await resp.json();
        updateSavedCountDisplay(data.total);
    } catch (err) {
        // Silently fail
    }
}

function updateSavedCountDisplay(count) {
    var badge = document.getElementById("saved-count");
    if (count > 0) {
        badge.textContent = count;
        badge.classList.remove("hidden");
    } else {
        badge.classList.add("hidden");
    }
}

// --- Status ---
function showStatus(message, type) {
    var el = document.getElementById("status");
    el.textContent = message;
    el.className = "status " + type;
    el.classList.remove("hidden");
}

function showSourceStatus(sources, total) {
    var parts = sources.map(function (s) {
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
function getScoreClass(score) {
    if (score >= 80) return "score-high";
    if (score >= 60) return "score-good";
    if (score >= 40) return "score-partial";
    return "score-weak";
}

function escapeHtml(text) {
    if (!text) return "";
    var el = document.createElement("span");
    el.textContent = text;
    return el.innerHTML;
}

// --- Pagination ---
async function loadPage(page) {
    try {
        var resp = await fetch("/api/results?page=" + page + "&sort=relevance_score&order=desc");
        var data = await resp.json();
        allJobs = data.results;
        currentPage = data.page;
        totalPages = data.total_pages;

        renderResults(data.results, "results");
        renderPagination(currentPage, totalPages);

        if (data.results.length > 0) {
            selectJob(data.results[0].id);
        }
    } catch (err) {
        console.error("Load page error:", err);
    }
}

function renderPagination(page, total) {
    var container = document.getElementById("pagination");
    if (total <= 1) {
        container.classList.add("hidden");
        return;
    }
    container.classList.remove("hidden");
    container.innerHTML =
        '<button class="btn-page" onclick="loadPage(' + (page - 1) + ')"' + (page <= 1 ? " disabled" : "") + ">" +
        '  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>' +
        "  Prev" +
        "</button>" +
        '<span class="page-info">Page ' + page + " of " + total + "</span>" +
        '<button class="btn-page" onclick="loadPage(' + (page + 1) + ')"' + (page >= total ? " disabled" : "") + ">" +
        "  Next" +
        '  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>' +
        "</button>";
}

// --- Search History ---
async function toggleSearchHistory() {
    var dropdown = document.getElementById("search-history-dropdown");
    if (historyOpen) {
        dropdown.classList.add("hidden");
        historyOpen = false;
        return;
    }
    try {
        var resp = await fetch("/api/search-history?limit=10");
        var data = await resp.json();
        if (data.searches.length === 0) {
            dropdown.innerHTML = '<div class="history-empty">No recent searches</div>';
        } else {
            dropdown.innerHTML = data.searches.map(function (s) {
                var loc = s.location ? " \u2014 " + escapeHtml(s.location) : "";
                return '<button class="history-item" onclick="rerunSearch(\'' +
                    escapeHtml(s.query).replace(/'/g, "\\'") + "', '" +
                    escapeHtml(s.location || "").replace(/'/g, "\\'") + "')\">" +
                    '<span class="history-query">' + escapeHtml(s.query) + loc + "</span>" +
                    '<span class="history-count">' + (s.result_count || 0) + " results</span>" +
                    "</button>";
            }).join("");
        }
        dropdown.classList.remove("hidden");
        historyOpen = true;
    } catch (err) {
        console.error("History fetch error:", err);
    }
}

function rerunSearch(query, location) {
    document.getElementById("query").value = query;
    document.getElementById("location").value = location;
    document.getElementById("search-history-dropdown").classList.add("hidden");
    historyOpen = false;
    document.getElementById("search-form").dispatchEvent(new Event("submit"));
}

// Close history dropdown on outside click
document.addEventListener("click", function (e) {
    if (!historyOpen) return;
    var dropdown = document.getElementById("search-history-dropdown");
    var btn = document.getElementById("history-btn");
    if (!dropdown.contains(e.target) && !btn.contains(e.target)) {
        dropdown.classList.add("hidden");
        historyOpen = false;
    }
});

// --- CSV Export ---
function exportCSV() {
    window.location.href = "/api/export";
}

// --- What's New ---
async function checkForNewJobs() {
    try {
        var resp = await fetch("/api/new-count");
        var data = await resp.json();
        var badge = document.getElementById("new-count");
        if (data.count > 0) {
            badge.textContent = data.count;
            badge.classList.remove("hidden");

            // Fetch the new job IDs so we can show NEW badges on cards
            var whatsResp = await fetch("/api/whats-new");
            var whatsData = await whatsResp.json();
            newJobIds = new Set();
            whatsData.results.forEach(function (job) {
                newJobIds.add(job.id);
            });
        } else {
            badge.classList.add("hidden");
        }

        // Record visit after a short delay so user sees the badge first
        setTimeout(function () {
            fetch("/api/visit", { method: "POST" });
        }, 3000);
    } catch (err) {
        // Silently fail
    }
}

async function loadWhatsNew() {
    try {
        var resp = await fetch("/api/whats-new");
        var data = await resp.json();
        var info = document.getElementById("whats-new-info");
        var emptyEl = document.getElementById("whats-new-empty");

        if (data.results.length > 0) {
            info.textContent = data.results.length + " new job(s) since " + formatTimestamp(data.since);
            info.classList.remove("hidden");
            emptyEl.classList.add("hidden");
            renderResults(data.results, "whats-new-results");
        } else {
            info.classList.add("hidden");
            emptyEl.classList.remove("hidden");
            document.getElementById("whats-new-results").innerHTML = "";
        }
    } catch (err) {
        console.error("Load what's new failed:", err);
    }
}

function formatTimestamp(iso) {
    if (!iso) return "unknown";
    try {
        var d = new Date(iso + "Z");
        return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
            " at " + d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
    } catch (e) {
        return iso;
    }
}

// --- Init ---
document.addEventListener("DOMContentLoaded", function () {
    updateSavedCount();
    checkForNewJobs();
});
