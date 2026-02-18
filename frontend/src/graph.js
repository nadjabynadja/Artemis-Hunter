/**
 * Cytoscape.js graph visualization for Artemis Hunter.
 */

const ENTITY_COLORS = {
    Person: '#58a6ff',
    Organization: '#bc8cff',
    Location: '#3fb950',
    Event: '#d29922',
    Document: '#8b949e',
    Infrastructure: '#f0883e',
    Financial: '#f778ba',
};

const ENTITY_SHAPES = {
    Person: 'ellipse',
    Organization: 'round-rectangle',
    Location: 'diamond',
    Event: 'star',
    Document: 'rectangle',
    Infrastructure: 'hexagon',
    Financial: 'triangle',
};

let cy = null;

/**
 * Initialize the Cytoscape graph instance.
 */
function initGraph() {
    cy = cytoscape({
        container: document.getElementById('cy'),
        style: [
            {
                selector: 'node',
                style: {
                    'label': 'data(label)',
                    'background-color': 'data(color)',
                    'shape': 'data(shape)',
                    'width': 40,
                    'height': 40,
                    'font-size': '10px',
                    'color': '#e6edf3',
                    'text-valign': 'bottom',
                    'text-margin-y': 6,
                    'text-outline-width': 2,
                    'text-outline-color': '#0d1117',
                    'border-width': 2,
                    'border-color': '#30363d',
                },
            },
            {
                selector: 'node:selected',
                style: {
                    'border-width': 3,
                    'border-color': '#58a6ff',
                    'width': 50,
                    'height': 50,
                },
            },
            {
                selector: 'edge',
                style: {
                    'width': 2,
                    'line-color': '#30363d',
                    'target-arrow-color': '#30363d',
                    'target-arrow-shape': 'triangle',
                    'curve-style': 'bezier',
                    'label': 'data(label)',
                    'font-size': '8px',
                    'color': '#8b949e',
                    'text-rotation': 'autorotate',
                    'text-outline-width': 1,
                    'text-outline-color': '#0d1117',
                },
            },
            {
                selector: 'edge:selected',
                style: {
                    'width': 3,
                    'line-color': '#58a6ff',
                    'target-arrow-color': '#58a6ff',
                },
            },
        ],
        layout: { name: 'cose', animate: true },
        minZoom: 0.2,
        maxZoom: 5,
    });

    // Node click handler
    cy.on('tap', 'node', function (evt) {
        const node = evt.target;
        showEntityDetail(node.data());
    });

    // Background click clears selection
    cy.on('tap', function (evt) {
        if (evt.target === cy) {
            clearEntityDetail();
        }
    });
}

/**
 * Add nodes and edges to the graph from API data.
 * @param {Object} data - Object with 'nodes' and 'edges' arrays.
 */
function addGraphData(data) {
    if (!cy) return;

    const elements = [];

    // Add nodes
    for (const node of (data.nodes || [])) {
        const entityType = node.entity_type || 'Document';
        const name = node.name || node.title || node.entity_name || node.id;

        if (cy.getElementById(node.id).length === 0) {
            elements.push({
                group: 'nodes',
                data: {
                    id: node.id,
                    label: truncate(name, 20),
                    fullName: name,
                    entityType: entityType,
                    color: ENTITY_COLORS[entityType] || '#8b949e',
                    shape: ENTITY_SHAPES[entityType] || 'ellipse',
                    ...node,
                },
            });
        }
    }

    // Add edges
    for (const edge of (data.edges || [])) {
        const edgeId = `${edge.source}-${edge.relationship}-${edge.target}`;
        if (cy.getElementById(edgeId).length === 0) {
            elements.push({
                group: 'edges',
                data: {
                    id: edgeId,
                    source: edge.source,
                    target: edge.target,
                    label: formatRelLabel(edge.relationship || ''),
                },
            });
        }
    }

    if (elements.length > 0) {
        cy.add(elements);
        runLayout();
    }
}

/**
 * Clear all graph data.
 */
function clearGraph() {
    if (cy) {
        cy.elements().remove();
    }
}

/**
 * Run the current layout.
 */
function runLayout(name) {
    if (!cy) return;
    const layoutName = name || document.getElementById('layout-select').value;
    cy.layout({
        name: layoutName,
        animate: true,
        animationDuration: 500,
        padding: 40,
    }).run();
}

/**
 * Fit graph to viewport.
 */
function fitGraph() {
    if (cy) {
        cy.fit(undefined, 40);
    }
}

/**
 * Show entity detail in the side panel.
 */
function showEntityDetail(data) {
    const panel = document.getElementById('entity-detail');
    const skipKeys = ['id', 'label', 'color', 'shape', 'fullName'];
    let html = '';

    html += `<div class="detail-row"><span class="detail-label">ID</span><span class="detail-value">${data.id}</span></div>`;
    html += `<div class="detail-row"><span class="detail-label">Name</span><span class="detail-value">${data.fullName || data.label}</span></div>`;

    for (const [key, value] of Object.entries(data)) {
        if (skipKeys.includes(key) || key.startsWith('_') || value === '' || value === null) continue;
        html += `<div class="detail-row"><span class="detail-label">${key}</span><span class="detail-value">${formatValue(value)}</span></div>`;
    }

    panel.innerHTML = html;
}

/**
 * Clear entity detail panel.
 */
function clearEntityDetail() {
    document.getElementById('entity-detail').innerHTML =
        '<p class="placeholder">Click a node to view details</p>';
}

// Helpers

function truncate(str, len) {
    return str.length > len ? str.substring(0, len) + '...' : str;
}

function formatRelLabel(label) {
    return label.replace(/_/g, ' ').toLowerCase();
}

function formatValue(val) {
    if (Array.isArray(val)) return val.join(', ');
    if (typeof val === 'object' && val !== null) return JSON.stringify(val);
    return String(val);
}
