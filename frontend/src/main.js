/**
 * Artemis Hunter — Main application entry point.
 * Wires up UI event handlers and initializes components.
 */

document.addEventListener('DOMContentLoaded', () => {
    initGraph();
    setupEventHandlers();
    startHealthCheck();
});

function setupEventHandlers() {
    // Search
    document.getElementById('search-btn').addEventListener('click', handleSearch);
    document.getElementById('search-input').addEventListener('keydown', (e) => {
        if (e.key === 'Enter') handleSearch();
    });

    // Ingest tabs
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => switchTab(tab.dataset.tab));
    });

    // Ingest actions
    document.getElementById('ingest-url-btn').addEventListener('click', handleIngestUrl);
    document.getElementById('scrape-url-btn').addEventListener('click', handleScrapeUrl);
    document.getElementById('ingest-text-btn').addEventListener('click', handleIngestText);
    document.getElementById('ingest-file-btn').addEventListener('click', handleIngestFile);

    // Query
    document.getElementById('query-btn').addEventListener('click', handleQuery);
    document.getElementById('query-text').addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) handleQuery();
    });

    // Graph controls
    document.getElementById('fit-btn').addEventListener('click', fitGraph);
    document.getElementById('reset-btn').addEventListener('click', () => {
        clearGraph();
        clearEntityDetail();
    });
    document.getElementById('layout-select').addEventListener('change', (e) => {
        runLayout(e.target.value);
    });
}

// --- Search ---

async function handleSearch() {
    const query = document.getElementById('search-input').value.trim();
    const entityType = document.getElementById('search-type').value;
    const resultsDiv = document.getElementById('search-results');

    if (!query) return;

    resultsDiv.innerHTML = '<div class="loading"></div>';

    try {
        const data = await searchEntities(query, entityType);
        renderSearchResults(data.results);
    } catch (err) {
        resultsDiv.innerHTML = `<p class="status-msg error">${err.message}</p>`;
    }
}

function renderSearchResults(results) {
    const div = document.getElementById('search-results');
    if (results.length === 0) {
        div.innerHTML = '<p style="color: var(--text-secondary); font-size: 12px;">No results found</p>';
        return;
    }

    div.innerHTML = results.map(r => `
        <div class="result-item" onclick="handleEntityClick('${r.id}', '${r.entity_type}')">
            <span>${escapeHtml(r.name)}</span>
            <span class="type-badge" style="background: ${ENTITY_COLORS[r.entity_type] || '#8b949e'}33; color: ${ENTITY_COLORS[r.entity_type] || '#8b949e'}">${r.entity_type}</span>
        </div>
    `).join('');
}

async function handleEntityClick(entityId, entityType) {
    try {
        const data = await getEntity(entityId, entityType, 1);
        if (data.relationships) {
            addGraphData(data.relationships);
        }
    } catch (err) {
        console.error('Failed to load entity:', err);
    }
}

// --- Ingest ---

function switchTab(tabId) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

    document.querySelector(`.tab[data-tab="${tabId}"]`).classList.add('active');
    document.getElementById(tabId).classList.add('active');
}

function showIngestStatus(message, isError = false) {
    const div = document.getElementById('ingest-status');
    div.textContent = message;
    div.className = `status-msg ${isError ? 'error' : 'success'}`;
}

async function handleIngestUrl() {
    const url = document.getElementById('ingest-url').value.trim();
    if (!url) return;

    try {
        const result = await ingestUrl(url);
        showIngestStatus(`Ingested: ${result.document_id}`);
        document.getElementById('ingest-url').value = '';
    } catch (err) {
        showIngestStatus(err.message, true);
    }
}

async function handleScrapeUrl() {
    const url = document.getElementById('ingest-url').value.trim();
    if (!url) return;

    try {
        const result = await scrapeUrl(url);
        showIngestStatus(`Scraped: ${result.document_id}`);
        document.getElementById('ingest-url').value = '';
    } catch (err) {
        showIngestStatus(err.message, true);
    }
}

async function handleIngestText() {
    const text = document.getElementById('ingest-text').value.trim();
    const title = document.getElementById('ingest-title').value.trim();
    if (!text) return;

    try {
        const result = await ingestText(text, title);
        showIngestStatus(`Ingested: ${result.document_id}`);
        document.getElementById('ingest-text').value = '';
        document.getElementById('ingest-title').value = '';
    } catch (err) {
        showIngestStatus(err.message, true);
    }
}

async function handleIngestFile() {
    const fileInput = document.getElementById('ingest-file');
    const file = fileInput.files[0];
    if (!file) return;

    const analystId = document.getElementById('analyst-id').value.trim();

    try {
        const result = await uploadFile(file, analystId);
        showIngestStatus(`Uploaded: ${result.document_id}`);
        fileInput.value = '';
    } catch (err) {
        showIngestStatus(err.message, true);
    }
}

// --- Query ---

async function handleQuery() {
    const question = document.getElementById('query-text').value.trim();
    const analystId = document.getElementById('analyst-id').value.trim();
    const responsePanel = document.getElementById('query-response');

    if (!question) return;
    if (!analystId) {
        responsePanel.innerHTML = '<p class="status-msg error">Please enter an analyst ID first</p>';
        return;
    }

    const queryBtn = document.getElementById('query-btn');
    queryBtn.disabled = true;
    responsePanel.innerHTML = '<div class="loading"></div> Analyzing...';

    try {
        const result = await submitQuery(question, analystId);
        renderQueryResponse(result);
    } catch (err) {
        responsePanel.innerHTML = `<p class="status-msg error">${escapeHtml(err.message)}</p>`;
    } finally {
        queryBtn.disabled = false;
    }
}

// --- Health Check ---

function startHealthCheck() {
    const indicator = document.getElementById('health-status');

    async function check() {
        const healthy = await checkHealth();
        indicator.className = `status-indicator ${healthy ? '' : 'offline'}`;
        indicator.title = healthy ? 'API connected' : 'API offline';
    }

    check();
    setInterval(check, 30000);
}
