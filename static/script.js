let originalText = "";
let detectedIssues = [];
let selectedCorrections = {};
const $ = id => document.getElementById(id);


async function checkSpelling() {

    originalText = document.getElementById("inputText").value;

    if (!originalText.trim()) {
        alert("Please enter some text.");
        return;
    }

    const response = await fetch("/api/check", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            text: originalText,
            approach: $("approach").value
        })
    });

    const data = await response.json();

    if (!response.ok) {
        alert(data.error || "Unable to check text.");
        return;
    }

    detectedIssues = data.issues;
    selectedCorrections = {};

    document.getElementById("originalText").textContent =
        originalText;

    document.getElementById("correctedText").textContent =
        originalText;

    displayHighlightedText();
    displayCandidates();
}


// Highlight errors in original text
function displayHighlightedText() {

    let html = "";
    let position = 0;

    detectedIssues.forEach((issue, index) => {

        html += escapeHtml(
            originalText.substring(position, issue.start)
        );

        html += `<span class="error">${escapeHtml(issue.original)}</span>`;

        position = issue.end;
    });

    html += escapeHtml(originalText.substring(position));

    document.getElementById("highlightedText").innerHTML = html;
}


// Display correction candidates
function displayCandidates() {

    const container = document.getElementById("errorContainer");

    container.innerHTML = "";

    detectedIssues.forEach((issue, index) => {

        let html = `
            <div class="error-card">

                <h3>${escapeHtml(issue.original)}</h3>

                <p>Type: ${escapeHtml(issue.type)}</p>

                <p>Suggested corrections:</p>

                <select id="candidate_${index}">
        `;

        issue.candidates.forEach((candidate, candidateIndex) => {

            html += `
                <option value="${candidateIndex}">
                    ${escapeHtml(candidate.word)}
                    (Score: ${candidate.combined_score})
                </option>
            `;
        });

        html += `
                </select>

                <button onclick="acceptCorrection(${index})">
                    Accept
                </button>

                <button onclick="rejectCorrection(${index})">
                    Reject
                </button>

                <h4>Candidate Ranking</h4>

                <table>
                    <tr>
                        <th>Candidate</th>
                        <th>Combined Score</th>
                        <th>Spelling Score</th>
                        <th>Context Score</th>
                    </tr>
        `;

        issue.candidates.forEach(candidate => {

            html += `
                <tr>
                    <td>${escapeHtml(candidate.word)}</td>
                    <td>${candidate.combined_score}</td>
                    <td>${candidate.spelling_score}</td>
                    <td>${candidate.context_score}</td>
                </tr>
            `;
        });

        html += `
                </table>
            </div>
        `;

        container.innerHTML += html;
    });
}


// Accept selected correction
function acceptCorrection(index) {

    const select = document.getElementById(
        `candidate_${index}`
    );

    const candidateIndex = Number(select.value);

    const candidate =
        detectedIssues[index].candidates[candidateIndex];

    selectedCorrections[index] = candidate.word;

    alert(
        "Accepted: " +
        detectedIssues[index].original +
        " -> " + candidate.word
    );
}


// Reject correction
function rejectCorrection(index) {

    selectedCorrections[index] = null;

    alert(
        "Rejected correction for: " +
        detectedIssues[index].original
    );
}


// Apply accepted corrections
async function applyCorrections() {

    const corrections = [];

    detectedIssues.forEach((issue, index) => {

        if (
            Object.prototype.hasOwnProperty.call(
                selectedCorrections, index
            ) &&
            selectedCorrections[index] !== null
        ) {

            corrections.push({
                start: issue.start,
                end: issue.end,
                replacement: selectedCorrections[index]
            });
        }
    });

    const response = await fetch("/api/apply", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            original_text: originalText,
            corrections: corrections
        })
    });

    const data = await response.json();

    document.getElementById("correctedText").textContent =
        data.corrected_text;
}


// Prevent HTML injection
function escapeHtml(value) {

    return String(value).replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}