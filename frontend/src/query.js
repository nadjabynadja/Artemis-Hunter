/**
 * Query interface for Claude-powered intelligence analysis.
 */

const API_BASE = window.location.hostname === 'localhost'
    ? 'http://localhost:8000'
    : '';

/**
 * Submit a natural language query to the Claude reasoning agent.
 * @param {string} question - The analyst's question.
 * @param {string} analystId - The analyst ID.
 * @returns {Promise<Object>} The query response.
 */
async function submitQuery(question, analystId) {
    const response = await fetch(`${API_BASE}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            question: question,
            analyst_id: analystId,
        }),
    });

    if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.detail || `Query failed: ${response.status}`);
    }

    return response.json();
}

/**
 * Search for entities in the knowledge graph.
 * @param {string} query - Search string.
 * @param {string} entityType - Optional entity type filter.
 * @returns {Promise<Object>} Search results.
 */
async function searchEntities(query, entityType) {
    const params = new URLSearchParams({ q: query });
    if (entityType) params.set('entity_type', entityType);

    const response = await fetch(`${API_BASE}/graph/search?${params}`);
    if (!response.ok) throw new Error(`Search failed: ${response.status}`);
    return response.json();
}

/**
 * Get entity details and relationships.
 * @param {string} entityId - Entity ID.
 * @param {string} entityType - Entity type.
 * @param {number} depth - Traversal depth.
 * @returns {Promise<Object>} Entity data with relationships.
 */
async function getEntity(entityId, entityType, depth = 1) {
    const response = await fetch(
        `${API_BASE}/graph/entity/${entityType}/${entityId}?depth=${depth}`
    );
    if (!response.ok) throw new Error(`Entity fetch failed: ${response.status}`);
    return response.json();
}

/**
 * Ingest a document by URL.
 * @param {string} url - URL to ingest.
 * @returns {Promise<Object>} Ingest result.
 */
async function ingestUrl(url) {
    const response = await fetch(`${API_BASE}/ingest/document`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: url }),
    });
    if (!response.ok) throw new Error(`Ingest failed: ${response.status}`);
    return response.json();
}

/**
 * Ingest raw text content.
 * @param {string} text - Text to ingest.
 * @param {string} title - Document title.
 * @returns {Promise<Object>} Ingest result.
 */
async function ingestText(text, title) {
    const response = await fetch(`${API_BASE}/ingest/document`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: text, title: title }),
    });
    if (!response.ok) throw new Error(`Ingest failed: ${response.status}`);
    return response.json();
}

/**
 * Scrape a URL using Playwright.
 * @param {string} url - URL to scrape.
 * @returns {Promise<Object>} Scrape result.
 */
async function scrapeUrl(url) {
    const response = await fetch(`${API_BASE}/ingest/scrape`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: url }),
    });
    if (!response.ok) throw new Error(`Scrape failed: ${response.status}`);
    return response.json();
}

/**
 * Upload a file for ingestion.
 * @param {File} file - File to upload.
 * @param {string} analystId - Analyst ID.
 * @returns {Promise<Object>} Ingest result.
 */
async function uploadFile(file, analystId) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('analyst_id', analystId);

    const response = await fetch(`${API_BASE}/ingest/document/upload`, {
        method: 'POST',
        body: formData,
    });
    if (!response.ok) throw new Error(`Upload failed: ${response.status}`);
    return response.json();
}

/**
 * Check API health.
 * @returns {Promise<boolean>} True if healthy.
 */
async function checkHealth() {
    try {
        const response = await fetch(`${API_BASE}/health`);
        return response.ok;
    } catch {
        return false;
    }
}

/**
 * Render query response to the DOM.
 * @param {Object} result - Query response object.
 */
function renderQueryResponse(result) {
    const panel = document.getElementById('query-response');

    const confidenceClass = result.confidence.toLowerCase();

    let html = '';
    html += `<div class="answer-section">`;
    html += `<h4>Answer <span class="confidence-badge ${confidenceClass}">${result.confidence}</span></h4>`;
    html += `<p>${escapeHtml(result.answer)}</p>`;
    html += `</div>`;

    if (result.entities_referenced.length > 0) {
        html += `<div class="answer-section">`;
        html += `<h4>Entities Referenced</h4>`;
        html += `<p>${result.entities_referenced.map(id => `<code>${id}</code>`).join(', ')}</p>`;
        html += `</div>`;
    }

    if (result.documents_cited.length > 0) {
        html += `<div class="answer-section">`;
        html += `<h4>Documents Cited</h4>`;
        html += `<p>${result.documents_cited.map(id => `<code>${id}</code>`).join(', ')}</p>`;
        html += `</div>`;
    }

    if (result.reasoning_chain.length > 0) {
        html += `<div class="answer-section">`;
        html += `<h4>Reasoning Chain</h4>`;
        for (const step of result.reasoning_chain) {
            html += `<p style="color: var(--text-secondary); font-size: 12px; margin-bottom: 4px;">• ${escapeHtml(step).substring(0, 200)}${step.length > 200 ? '...' : ''}</p>`;
        }
        html += `</div>`;
    }

    panel.innerHTML = html;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
