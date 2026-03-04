/**
 * Clara Answers Dashboard — Application Logic
 * Loads pipeline outputs from local JSON files and renders diffs/changelogs.
 */

// ── State ──────────────────────────────────────────────────────────────────
let currentAccount = null;
let accountData = {};

// ── File Loading (via <input> for local file access) ───────────────────────

/**
 * Since this dashboard runs as a local HTML file (no server),
 * we use a directory picker to load the outputs folder.
 * Alternative: serve via a simple Python HTTP server.
 */

// Check if running via HTTP or file://
const isHTTP = window.location.protocol.startsWith('http');

// ── Init ───────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    setupTabs();

    if (isHTTP) {
        // If served via HTTP, auto-discover accounts
        discoverAccounts();
    } else {
        // If opened as file://, show instructions
        document.getElementById('noData').innerHTML = `
            <p>📋 To use the dashboard, start a local server:</p>
            <code>cd ${getProjectRoot()} && python -m http.server 8080</code>
            <p style="margin-top: 1rem; color: var(--text-muted)">Then open <a href="http://localhost:8080/dashboard/" style="color: var(--accent-light)">http://localhost:8080/dashboard/</a></p>
        `;
    }
});

function getProjectRoot() {
    // Estimate project root from current URL
    const path = window.location.pathname;
    const parts = path.split('/');
    parts.pop(); // remove index.html
    parts.pop(); // remove dashboard
    return parts.join('/') || '.';
}

// ── Account Discovery ──────────────────────────────────────────────────────
async function discoverAccounts() {
    try {
        // Try to fetch the accounts index
        const response = await fetch('../outputs/accounts_index.json');
        if (response.ok) {
            const index = await response.json();
            populateAccountList(index.accounts);
            return;
        }
    } catch (e) {
        // Fall through
    }

    // Fallback: try known account IDs
    const knownAccounts = [
        'bens-electric', 'fireshield-protection', 'coolbreeze-hvac',
        'safeguard-alarms', 'proplumb-services'
    ];

    const found = [];
    for (const id of knownAccounts) {
        try {
            const resp = await fetch(`../outputs/accounts/${id}/v1/account_memo.json`);
            if (resp.ok) {
                const memo = await resp.json();
                found.push({ id: id, name: memo.company_name || id });
            }
        } catch (e) { /* skip */ }
    }

    if (found.length > 0) {
        populateAccountList(found);
        document.getElementById('noData').classList.add('hidden');
    }
}

function populateAccountList(accounts) {
    const select = document.getElementById('accountSelect');
    select.innerHTML = '<option value="">— Choose an account —</option>';
    accounts.forEach(acc => {
        const opt = document.createElement('option');
        opt.value = acc.id;
        opt.textContent = `${acc.name} (${acc.id})`;
        select.appendChild(opt);
    });

    if (accounts.length > 0) {
        document.getElementById('noData').classList.add('hidden');
    }
}

function refreshAccounts() {
    discoverAccounts();
}

// ── Load Account Data ──────────────────────────────────────────────────────
async function loadAccount() {
    const select = document.getElementById('accountSelect');
    const accountId = select.value;
    if (!accountId) return;

    currentAccount = accountId;
    accountData = { v1: {}, v2: {} };

    // Load v1 data
    try {
        const memoResp = await fetch(`../outputs/accounts/${accountId}/v1/account_memo.json`);
        if (memoResp.ok) accountData.v1.memo = await memoResp.json();
    } catch (e) { console.warn('v1 memo not found'); }

    try {
        const specResp = await fetch(`../outputs/accounts/${accountId}/v1/agent_spec.json`);
        if (specResp.ok) accountData.v1.spec = await specResp.json();
    } catch (e) { console.warn('v1 spec not found'); }

    // Load v2 data
    try {
        const memoResp = await fetch(`../outputs/accounts/${accountId}/v2/account_memo.json`);
        if (memoResp.ok) accountData.v2.memo = await memoResp.json();
    } catch (e) { console.warn('v2 memo not found'); }

    try {
        const specResp = await fetch(`../outputs/accounts/${accountId}/v2/agent_spec.json`);
        if (specResp.ok) accountData.v2.spec = await specResp.json();
    } catch (e) { console.warn('v2 spec not found'); }

    // Load changes
    try {
        const changesResp = await fetch(`../outputs/accounts/${accountId}/v2/changes.json`);
        if (changesResp.ok) accountData.changes = await changesResp.json();
    } catch (e) { console.warn('changes not found'); }

    // Load changelog
    try {
        const changelogResp = await fetch(`../outputs/accounts/${accountId}/v2/changelog.md`);
        if (changelogResp.ok) accountData.changelog = await changelogResp.text();
    } catch (e) { console.warn('changelog not found'); }

    renderAccount();
}

// ── Render Account ─────────────────────────────────────────────────────────
function renderAccount() {
    document.getElementById('accountView').classList.remove('hidden');
    document.getElementById('noData').classList.add('hidden');

    const memo = accountData.v2.memo || accountData.v1.memo;
    if (!memo) return;

    // Summary cards
    document.getElementById('companyName').textContent = memo.company_name || '—';
    document.getElementById('currentVersion').textContent =
        accountData.v2.memo ? 'v2' : 'v1';
    document.getElementById('serviceCount').textContent =
        (memo.services_supported || []).length;
    document.getElementById('changeCount').textContent =
        accountData.changes ? accountData.changes.changes.length : '—';
    document.getElementById('unknownCount').textContent =
        (memo.questions_or_unknowns || []).length;

    // Show v1 memo by default
    showVersion('memo', 'v1');
    showVersion('agent', 'v1');

    // Render changelog
    renderChangelog();
}

// ── Version Toggle ─────────────────────────────────────────────────────────
function showVersion(type, version) {
    const data = accountData[version];
    let content;

    if (type === 'memo') {
        content = data.memo ? JSON.stringify(data.memo, null, 2) : 'No data available';
        document.getElementById('memoContent').textContent = content;
        if (data.memo) {
            document.getElementById('memoContent').innerHTML = syntaxHighlightJSON(content);
        }
    } else if (type === 'agent') {
        content = data.spec ? JSON.stringify(data.spec, null, 2) : 'No data available';
        document.getElementById('agentContent').textContent = content;
        if (data.spec) {
            document.getElementById('agentContent').innerHTML = syntaxHighlightJSON(content);
        }
    }

    // Update toggle buttons
    const parent = type === 'memo' ? document.getElementById('tab-memo') :
                                      document.getElementById('tab-agent');
    parent.querySelectorAll('.ver-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.ver === version);
    });
}

// ── Diff Viewer ────────────────────────────────────────────────────────────
function showDiff(type) {
    const v1Data = type === 'memo' ? accountData.v1.memo : accountData.v1.spec;
    const v2Data = type === 'memo' ? accountData.v2.memo : accountData.v2.spec;

    if (!v1Data || !v2Data) {
        document.getElementById('diffLeft').textContent = v1Data ? JSON.stringify(v1Data, null, 2) : 'No v1 data';
        document.getElementById('diffRight').textContent = v2Data ? JSON.stringify(v2Data, null, 2) : 'No v2 data';
        return;
    }

    const v1Lines = JSON.stringify(v1Data, null, 2).split('\n');
    const v2Lines = JSON.stringify(v2Data, null, 2).split('\n');

    // Simple line-by-line diff
    const maxLines = Math.max(v1Lines.length, v2Lines.length);
    let leftHTML = '';
    let rightHTML = '';

    for (let i = 0; i < maxLines; i++) {
        const l = v1Lines[i] || '';
        const r = v2Lines[i] || '';

        if (l === r) {
            leftHTML += escapeHTML(l) + '\n';
            rightHTML += escapeHTML(r) + '\n';
        } else if (!l && r) {
            leftHTML += '\n';
            rightHTML += `<span class="diff-line-add">${escapeHTML(r)}</span>\n`;
        } else if (l && !r) {
            leftHTML += `<span class="diff-line-remove">${escapeHTML(l)}</span>\n`;
            rightHTML += '\n';
        } else {
            leftHTML += `<span class="diff-line-modify">${escapeHTML(l)}</span>\n`;
            rightHTML += `<span class="diff-line-modify">${escapeHTML(r)}</span>\n`;
        }
    }

    document.getElementById('diffLeft').innerHTML = leftHTML;
    document.getElementById('diffRight').innerHTML = rightHTML;
}

// ── Changelog Renderer ─────────────────────────────────────────────────────
function renderChangelog() {
    const container = document.getElementById('changelogContent');

    if (!accountData.changes || !accountData.changes.changes.length) {
        container.innerHTML = '<p style="color: var(--text-muted)">No changes recorded.</p>';
        return;
    }

    let html = `<h2>Changelog: ${accountData.v1.memo?.company_name || currentAccount}</h2>`;
    html += `<p style="color: var(--text-secondary); margin-bottom: 1rem;">v1 → v2 | ${accountData.changes.changes.length} change(s)</p>`;

    accountData.changes.changes.forEach(change => {
        const cls = change.action === 'added' ? 'change-added' :
                    change.action === 'removed' ? 'change-removed' : 'change-modified';
        const icon = change.action === 'added' ? '✅' :
                     change.action === 'removed' ? '❌' : '✏️';

        html += `<div class="change-item ${cls}">`;
        html += `<div class="change-field">${icon} ${change.action.toUpperCase()}: ${change.field}</div>`;

        if (change.action === 'added') {
            html += `<div class="change-detail"><strong>Value:</strong> ${formatValue(change.new_value)}</div>`;
        } else if (change.action === 'removed') {
            html += `<div class="change-detail"><strong>Was:</strong> ${formatValue(change.old_value)}</div>`;
        } else {
            html += `<div class="change-detail"><strong>Before:</strong> ${formatValue(change.old_value)}</div>`;
            html += `<div class="change-detail"><strong>After:</strong> ${formatValue(change.new_value)}</div>`;
        }

        html += '</div>';
    });

    container.innerHTML = html;
}

// ── Tab Setup ──────────────────────────────────────────────────────────────
function setupTabs() {
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const tabId = tab.dataset.tab;

            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            document.querySelectorAll('.tab-content').forEach(tc => tc.classList.add('hidden'));
            document.getElementById(`tab-${tabId}`).classList.remove('hidden');

            // Auto-show diff when switching to diff tab
            if (tabId === 'diff') showDiff('memo');
        });
    });
}

// ── Utilities ──────────────────────────────────────────────────────────────
function escapeHTML(str) {
    return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function formatValue(val) {
    if (val === null || val === undefined) return '<em>(empty)</em>';
    if (typeof val === 'object') return `<code>${escapeHTML(JSON.stringify(val))}</code>`;
    return escapeHTML(String(val));
}

function syntaxHighlightJSON(json) {
    return json.replace(/("(?:\\u[a-z0-9]{4}|\\[^u]|[^\\"])*")(\s*:)?/g, (match, key, colon) => {
        if (colon) {
            return `<span style="color: var(--info)">${escapeHTML(key)}</span>:`;
        }
        return `<span style="color: var(--success)">${escapeHTML(match)}</span>`;
    })
    .replace(/\b(true|false)\b/g, '<span style="color: var(--warning)">$1</span>')
    .replace(/\bnull\b/g, '<span style="color: var(--text-muted)">null</span>')
    .replace(/\b(\d+\.?\d*)\b/g, '<span style="color: var(--danger)">$1</span>');
}
