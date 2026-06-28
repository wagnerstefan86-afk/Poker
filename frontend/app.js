/* ── APC Turnierverwaltung – Frontend SPA ────────────────────────────────── */
'use strict';

// ── API client ────────────────────────────────────────────────────────────────
const API = {
  token: localStorage.getItem('apc_token'),

  _headers() {
    const h = { 'Content-Type': 'application/json' };
    if (this.token) h['Authorization'] = `Bearer ${this.token}`;
    return h;
  },

  async _fetch(method, path, body) {
    const res = await fetch(`/api${path}`, {
      method,
      headers: this._headers(),
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (res.status === 401) { logout(); return; }
    const text = await res.text();
    let data;
    try { data = JSON.parse(text); } catch { data = text; }
    if (!res.ok) {
      const msg = data?.detail || data || `HTTP ${res.status}`;
      throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
    }
    return data;
  },

  get:    (p)    => API._fetch('GET',    p),
  post:   (p, b) => API._fetch('POST',   p, b),
  put:    (p, b) => API._fetch('PUT',    p, b),
  patch:  (p, b) => API._fetch('PATCH',  p, b),
  delete: (p)    => API._fetch('DELETE', p),
};

// ── Auth ──────────────────────────────────────────────────────────────────────
let currentUser = null;

async function login(username, password) {
  const data = await API.post('/auth/token', { username, password });
  API.token = data.access_token;
  localStorage.setItem('apc_token', data.access_token);
  currentUser = await API.get('/auth/me');
  showApp();
  router();
}

function logout() {
  API.token = null;
  currentUser = null;
  localStorage.removeItem('apc_token');
  showLogin();
}

// ── Router (hash-based) ───────────────────────────────────────────────────────
const routes = {
  '':                  viewDashboard,
  'dashboard':         viewDashboard,
  'players':           viewPlayers,
  'seasons':           viewSeasons,
  'seasons/new':       viewSeasonForm,
  'ranking':           viewRankingSelect,
};

function router() {
  const hash = location.hash.replace('#/', '').replace('#', '') || '';
  // dynamic routes
  let m;
  if ((m = hash.match(/^seasons\/(\d+)\/ranking$/)))    return viewSeasonRanking(+m[1]);
  if ((m = hash.match(/^seasons\/(\d+)$/)))             return viewSeasonDetail(+m[1]);
  if ((m = hash.match(/^days\/(\d+)$/)))                return viewDayDetail(+m[1]);
  if ((m = hash.match(/^rounds\/(\d+)$/)))              return viewRound(+m[1]);
  const fn = routes[hash];
  if (fn) fn();
  else viewDashboard();
}

window.addEventListener('hashchange', router);

// ── Bootstrap ─────────────────────────────────────────────────────────────────
(async () => {
  if (API.token) {
    try {
      currentUser = await API.get('/auth/me');
      showApp();
      router();
    } catch { showLogin(); }
  } else {
    showLogin();
  }
})();

function showLogin() {
  document.getElementById('app-header').classList.add('hidden');
  document.getElementById('app-root').innerHTML = renderLogin();
  document.getElementById('login-form').addEventListener('submit', async e => {
    e.preventDefault();
    const u = document.getElementById('login-user').value;
    const p = document.getElementById('login-pass').value;
    try { await login(u, p); } catch(err) { toast(err.message, 'error'); }
  });
}

function showApp() {
  document.getElementById('app-header').classList.remove('hidden');
  renderNav();
  document.getElementById('btn-logout').onclick = logout;
}

function renderNav() {
  const isAdmin = currentUser?.rolle === 'admin';
  document.getElementById('main-nav').innerHTML = `
    <a href="#/dashboard">Dashboard</a>
    <a href="#/seasons">Saisons</a>
    <a href="#/ranking">Rangliste</a>
    ${isAdmin ? '<a href="#/players">Spieler</a>' : ''}
  `;
}

// ── Toast ─────────────────────────────────────────────────────────────────────
function toast(msg, type = 'info') {
  const el = document.createElement('div');
  el.className = `toast toast-${type}`;
  el.textContent = msg;
  document.getElementById('toast-container').appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

// ── Modal ─────────────────────────────────────────────────────────────────────
function openModal(html, onLoad) {
  const overlay = document.getElementById('modal-overlay');
  document.getElementById('modal-content').innerHTML = html;
  overlay.classList.remove('hidden');
  document.getElementById('modal-close').onclick = closeModal;
  overlay.onclick = e => { if (e.target === overlay) closeModal(); };
  if (onLoad) onLoad();
}
function closeModal() {
  document.getElementById('modal-overlay').classList.add('hidden');
  document.getElementById('modal-content').innerHTML = '';
}

// ── Render helpers ────────────────────────────────────────────────────────────
function render(html) { document.getElementById('app-root').innerHTML = html; }

function statusBadge(s) {
  const map = {
    ANGELEGT: ['gray', 'Angelegt'], ANMELDUNG_OFFEN: ['blue', 'Anmeldung'],
    CHECK_IN: ['yellow', 'Check-in'], SEATING: ['yellow', 'Seating'],
    LIVE: ['green', 'Live'], ABGESCHLOSSEN: ['gray', 'Abgeschlossen'],
    offen: ['green', 'Offen'], geschlossen: ['gray', 'Geschlossen'],
  };
  const [cls, label] = map[s] || ['gray', s];
  return `<span class="badge badge-${cls}">${label}</span>`;
}

function typBadge(t) {
  return t === 'SNG'
    ? '<span class="badge badge-blue">SnG</span>'
    : '<span class="badge badge-green">MTT</span>';
}

// ── Views ─────────────────────────────────────────────────────────────────────

function renderLogin() {
  return `
  <div class="login-wrap">
    <div class="login-card">
      <h1>♠ APC Turnierverwaltung</h1>
      <form id="login-form">
        <div class="form-group">
          <label for="login-user">Benutzername</label>
          <input id="login-user" type="text" autocomplete="username" required>
        </div>
        <div class="form-group">
          <label for="login-pass">Passwort</label>
          <input id="login-pass" type="password" autocomplete="current-password" required>
        </div>
        <button type="submit" class="btn btn-primary" style="width:100%">Anmelden</button>
      </form>
    </div>
  </div>`;
}

// Dashboard
async function viewDashboard() {
  render(`<p class="text-muted">Lade…</p>`);
  try {
    const seasons = await API.get('/seasons');
    const open = seasons.filter(s => s.status === 'offen');
    render(`
      <h1 class="page-title">Dashboard</h1>
      <div class="btn-group" style="margin-bottom:1rem">
        <a href="#/seasons" class="btn btn-primary">Saisons verwalten</a>
        <a href="#/ranking" class="btn btn-ghost">Rangliste</a>
      </div>
      <h2 class="card-title" style="margin-top:1rem">Aktive Saisons</h2>
      ${open.length === 0 ? '<p class="text-muted">Keine aktiven Saisons.</p>' : ''}
      ${open.map(s => `
        <div class="card">
          <div class="flex gap-md" style="align-items:center">
            <div class="flex-1">
              <strong>${esc(s.bezeichnung)}</strong>
              ${typBadge(s.kategorie)} ${statusBadge(s.status)}
            </div>
            <a href="#/seasons/${s.id}" class="btn btn-primary btn-sm">Öffnen</a>
          </div>
        </div>
      `).join('')}
    `);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

// Season list
async function viewSeasons() {
  render(`<p class="text-muted">Lade…</p>`);
  const isAdmin = currentUser?.rolle === 'admin';
  try {
    const seasons = await API.get('/seasons');
    render(`
      <h1 class="page-title">Saisons</h1>
      ${isAdmin ? '<a href="#/seasons/new" class="btn btn-primary" style="margin-bottom:1rem">+ Neue Saison</a>' : ''}
      <div class="card">
        <table class="data-table">
          <thead><tr><th>Bezeichnung</th><th>Kategorie</th><th>Start</th><th>Status</th><th></th></tr></thead>
          <tbody>
            ${seasons.map(s => `
              <tr>
                <td>${esc(s.bezeichnung)}</td>
                <td>${typBadge(s.kategorie)}</td>
                <td>${s.start_datum || '–'}</td>
                <td>${statusBadge(s.status)}</td>
                <td><a href="#/seasons/${s.id}" class="btn btn-ghost btn-sm">Details</a></td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    `);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

// Season form (new)
function viewSeasonForm() {
  const isAdmin = currentUser?.rolle === 'admin';
  if (!isAdmin) { toast('Nur Admins können Saisons anlegen.', 'error'); return; }
  render(`
    <h1 class="page-title">Neue Saison</h1>
    <div class="card" style="max-width:480px">
      <form id="season-form">
        <div class="form-group">
          <label>Bezeichnung</label>
          <input type="text" id="s-bez" required placeholder="z.B. SnG-Saison 2025">
        </div>
        <div class="form-group">
          <label>Kategorie</label>
          <select id="s-kat">
            <option value="SNG">SnG</option>
            <option value="MTT">MTT</option>
          </select>
        </div>
        <div class="form-group">
          <label>Start-Datum</label>
          <input type="date" id="s-start" required>
        </div>
        <div class="form-group">
          <label>Ende-Datum (optional)</label>
          <input type="date" id="s-end">
        </div>
        <div class="btn-group">
          <button type="submit" class="btn btn-primary">Anlegen</button>
          <a href="#/seasons" class="btn btn-ghost">Abbrechen</a>
        </div>
      </form>
    </div>
  `);
  document.getElementById('season-form').onsubmit = async e => {
    e.preventDefault();
    try {
      const s = await API.post('/seasons', {
        bezeichnung: document.getElementById('s-bez').value,
        kategorie:   document.getElementById('s-kat').value,
        start_datum: document.getElementById('s-start').value,
        ende_datum:  document.getElementById('s-end').value || null,
      });
      toast('Saison angelegt!', 'success');
      location.hash = `#/seasons/${s.id}`;
    } catch(err) { toast(err.message, 'error'); }
  };
}

// Season detail
async function viewSeasonDetail(seasonId) {
  render(`<p class="text-muted">Lade…</p>`);
  const isAdmin = currentUser?.rolle === 'admin';
  try {
    const [season, days] = await Promise.all([
      API.get(`/seasons/${seasonId}`),
      API.get(`/seasons/${seasonId}/days`),
    ]);
    render(`
      <div class="flex gap-md" style="align-items:center;margin-bottom:.5rem">
        <h1 class="page-title" style="margin:0;flex:1">${esc(season.bezeichnung)}</h1>
        ${typBadge(season.kategorie)} ${statusBadge(season.status)}
      </div>
      <div class="btn-group" style="margin-bottom:1.2rem">
        <a href="#/seasons/${seasonId}/ranking" class="btn btn-ghost btn-sm">Rangliste</a>
        ${isAdmin && season.status === 'offen' ? `<button class="btn btn-danger btn-sm" onclick="closeSeason(${seasonId})">Saison schließen</button>` : ''}
      </div>
      <div class="flex gap-md" style="align-items:center;margin-bottom:.5rem">
        <h2 class="card-title" style="margin:0;flex:1">Spieltage</h2>
        ${season.status === 'offen' ? `<button class="btn btn-primary btn-sm" onclick="openAddDayModal(${seasonId}, '${season.kategorie}')">+ Spieltag</button>` : ''}
      </div>
      ${days.length === 0 ? '<p class="text-muted">Noch keine Spieltage.</p>' : ''}
      ${days.map(d => `
        <div class="card">
          <div class="flex gap-md" style="align-items:center">
            <div class="flex-1">
              <strong>${d.datum}</strong> ${typBadge(d.typ)}
            </div>
            <a href="#/days/${d.id}" class="btn btn-primary btn-sm">Öffnen</a>
          </div>
        </div>
      `).join('')}
    `);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

window.closeSeason = async function(seasonId) {
  if (!confirm('Saison wirklich schließen? Diese Aktion kann nicht rückgängig gemacht werden.')) return;
  try {
    await API.post(`/seasons/${seasonId}/close`);
    toast('Saison geschlossen.', 'success');
    viewSeasonDetail(seasonId);
  } catch(err) { toast(err.message, 'error'); }
};

window.openAddDayModal = function(seasonId, typ) {
  openModal(`
    <h2 style="margin-bottom:1rem">Spieltag hinzufügen</h2>
    <form id="add-day-form">
      <div class="form-group">
        <label>Datum</label>
        <input type="date" id="day-datum" required>
      </div>
      <div class="form-group">
        <label>Typ</label>
        <select id="day-typ">
          <option value="SNG" ${typ === 'SNG' ? 'selected' : ''}>SnG</option>
          <option value="MTT" ${typ === 'MTT' ? 'selected' : ''}>MTT</option>
        </select>
      </div>
      <div class="btn-group">
        <button type="submit" class="btn btn-primary">Anlegen</button>
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
      </div>
    </form>
  `, () => {
    document.getElementById('add-day-form').onsubmit = async e => {
      e.preventDefault();
      try {
        const day = await API.post(`/seasons/${seasonId}/days`, {
          datum: document.getElementById('day-datum').value,
          typ:   document.getElementById('day-typ').value,
        });
        closeModal();
        toast('Spieltag angelegt!', 'success');
        location.hash = `#/days/${day.id}`;
      } catch(err) { toast(err.message, 'error'); }
    };
  });
};

// Day detail
async function viewDayDetail(dayId) {
  render(`<p class="text-muted">Lade…</p>`);
  try {
    const [day, rounds] = await Promise.all([
      API.get(`/days/${dayId}`),
      API.get(`/days/${dayId}/rounds`),
    ]);
    render(`
      <h1 class="page-title">Spieltag ${day.datum}</h1>
      <p class="page-subtitle">${typBadge(day.typ)}</p>
      <div class="flex gap-md" style="align-items:center;margin-bottom:.5rem">
        <h2 class="card-title" style="margin:0;flex:1">Runden</h2>
        <button class="btn btn-primary btn-sm" onclick="addRound(${dayId})">+ Runde</button>
      </div>
      ${rounds.length === 0 ? '<p class="text-muted">Noch keine Runden.</p>' : ''}
      ${rounds.map(r => `
        <div class="card">
          <div class="flex gap-md" style="align-items:center">
            <div class="flex-1">
              <strong>Runde ${r.nummer}</strong> ${statusBadge(r.status)}
            </div>
            <a href="#/rounds/${r.id}" class="btn btn-primary btn-sm">Öffnen</a>
          </div>
        </div>
      `).join('')}
    `);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

window.addRound = async function(dayId) {
  try {
    const r = await API.post(`/days/${dayId}/rounds`, {});
    toast(`Runde ${r.nummer} angelegt!`, 'success');
    location.hash = `#/rounds/${r.id}`;
  } catch(err) { toast(err.message, 'error'); }
};

// Round view (main operator screen)
async function viewRound(roundId) {
  render(`<p class="text-muted">Lade…</p>`);
  try {
    const rnd = await API.get(`/rounds/${roundId}`);
    renderRoundView(rnd);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

function renderRoundView(rnd) {
  const s = rnd.status;
  const actionBar = buildActionBar(rnd);
  const tablesSec = buildTablesSection(rnd);
  const unassigned = rnd.unassigned_entries || [];

  render(`
    <div class="flex gap-md" style="align-items:center;margin-bottom:.5rem">
      <h1 class="page-title" style="margin:0;flex:1">Runde ${rnd.nummer}</h1>
      ${statusBadge(s)}
    </div>
    ${actionBar}
    ${unassigned.length > 0 ? `
      <div class="card">
        <div class="card-title">Eingecheckt (ohne Tischzuweisung)</div>
        <div class="seat-grid">
          ${unassigned.map(e => renderEntryCard(e, rnd)).join('')}
        </div>
      </div>
    ` : ''}
    ${tablesSec}
  `);
  attachRoundHandlers(rnd);
}

function buildActionBar(rnd) {
  const s = rnd.status;
  const btns = [];

  if (s === 'ANGELEGT')
    btns.push(`<button class="btn btn-primary" onclick="roundAction(${rnd.id},'open-checkin')">Check-in öffnen</button>`);
  if (s === 'CHECK_IN') {
    btns.push(`<button class="btn btn-success" onclick="doSeating(${rnd.id})">Seating durchführen</button>`);
    btns.push(`<button class="btn btn-primary" onclick="openCheckinModal(${rnd.id})">Spieler einchecken</button>`);
    btns.push(`<button class="btn btn-warning" onclick="openWalkinModal(${rnd.id})">Walk-in / Gast</button>`);
    btns.push(`<button class="btn btn-neutral" onclick="openGhostModal(${rnd.id})">Ghost hinzufügen</button>`);
  }
  if (s === 'SEATING')
    btns.push(`<button class="btn btn-success" onclick="roundAction(${rnd.id},'start')">Runde starten (Live)</button>`);
  if (s === 'LIVE') {
    btns.push(`<button class="btn btn-warning" onclick="openGhostCutoffConfirm(${rnd.id})">Ghost-Cutoff (Ende Level 2)</button>`);
    btns.push(`<button class="btn btn-danger" onclick="openFinishConfirm(${rnd.id})">Runde abschließen</button>`);
    btns.push(`<button class="btn btn-neutral" onclick="suggestBalance(${rnd.id})">MTT Balance</button>`);
  }

  return btns.length > 0
    ? `<div class="btn-group" style="margin-bottom:1rem">${btns.join('')}</div>`
    : '';
}

function buildTablesSection(rnd) {
  if (!rnd.tables || rnd.tables.length === 0) return '';
  return rnd.tables.map(t => {
    const active = t.entries.filter(e => e.status === 'SEATED').length;
    return `
      <div class="table-section">
        <div class="table-header">
          <h3>Tisch ${t.nummer}</h3>
          ${t.n_real != null ? `<span class="badge badge-blue">N=${t.n_real}</span>` : ''}
          <span class="text-muted" style="font-size:.85rem">${active} aktiv</span>
        </div>
        <div class="seat-grid">
          ${t.entries.map(e => renderEntryCard(e, rnd)).join('')}
        </div>
      </div>
    `;
  }).join('');
}

function renderEntryCard(e, rnd) {
  let cls = '';
  let statusLabel = '';
  let actions = '';

  if (e.ist_ghost && e.status === 'GHOST_ACTIVE') {
    cls = 'ghost';
    statusLabel = '👻 Ghost';
    if (rnd.status === 'LIVE') {
      actions = `<button class="btn btn-success btn-sm" onclick="openClaimModal(${e.id},${rnd.id})">Abholen</button>`;
    }
  } else if (e.status === 'GHOST_REMOVED') {
    cls = 'finished';
    statusLabel = 'Ghost entfernt';
  } else if (e.status === 'FINISHED') {
    cls = e.platzierung === 1 ? 'winner' : 'finished';
    statusLabel = e.platzierung != null ? `Platz ${e.platzierung}` : 'Ausgeschieden';
    if (e.gesamtpunkte != null)
      statusLabel += ` · ${e.gesamtpunkte} Pkt`;
  } else if (e.status === 'SEATED') {
    statusLabel = 'Aktiv';
    if (rnd.status === 'LIVE') {
      actions = `<button class="btn btn-danger btn-sm" onclick="eliminateEntry(${e.id},${rnd.id})">Ausscheiden</button>`;
    }
    if (rnd.status === 'LIVE') {
      actions += `<button class="btn btn-neutral btn-sm" style="margin-top:.25rem" onclick="openMoveTableModal(${e.id},${rnd.id})">Tisch wechseln</button>`;
    }
  } else {
    statusLabel = e.status;
  }

  if (rnd.status === 'CHECK_IN' && e.status === 'REGISTERED') {
    actions = `<button class="btn btn-danger btn-sm" onclick="removeEntry(${e.id},${rnd.id})">Entfernen</button>`;
  }

  return `
    <div class="seat-card ${cls}">
      ${e.sitz_nummer != null ? `<div class="seat-num">Sitz ${e.sitz_nummer}</div>` : ''}
      <div class="seat-name">${esc(e.player_name || '–')}</div>
      <div class="seat-status text-muted">${statusLabel}</div>
      ${actions ? `<div style="margin-top:.4rem">${actions}</div>` : ''}
    </div>
  `;
}

function attachRoundHandlers(rnd) { /* handlers are inline */ }

// Round actions
window.roundAction = async function(roundId, action) {
  try {
    await API.post(`/rounds/${roundId}/${action}`);
    toast('Status aktualisiert.', 'success');
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

window.doSeating = async function(roundId) {
  try {
    await API.post(`/rounds/${roundId}/seating`);
    toast('Seating erstellt!', 'success');
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Check-in modal
window.openCheckinModal = function(roundId) {
  openModal(`
    <h2 style="margin-bottom:1rem">Spieler einchecken</h2>
    <input type="text" id="checkin-search" placeholder="Spieler suchen…" style="margin-bottom:.75rem">
    <div id="checkin-results"></div>
  `, async () => {
    let players = await API.get('/players');
    const res = document.getElementById('checkin-results');
    const renderList = (list) => {
      if (list.length === 0) { res.innerHTML = '<p class="text-muted">Keine Spieler gefunden.</p>'; return; }
      res.innerHTML = list.slice(0, 20).map(p => `
        <div class="flex gap-sm" style="margin-bottom:.4rem;align-items:center">
          <span class="flex-1">${esc(p.name)} <span class="text-muted">(${p.typ})</span></span>
          <button class="btn btn-success btn-sm" onclick="doCheckin(${roundId},${p.id})">Einchecken</button>
        </div>
      `).join('');
    };
    renderList(players);
    document.getElementById('checkin-search').oninput = e => {
      const q = e.target.value.toLowerCase();
      renderList(q ? players.filter(p => p.name.toLowerCase().includes(q)) : players);
    };
  });
};

window.doCheckin = async function(roundId, playerId) {
  try {
    await API.post(`/rounds/${roundId}/checkin`, { player_id: playerId });
    toast('Spieler eingecheckt!', 'success');
    closeModal();
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Walk-in modal
window.openWalkinModal = function(roundId) {
  openModal(`
    <h2 style="margin-bottom:1rem">Walk-in / Gast erfassen</h2>
    <form id="walkin-form">
      <div class="form-group">
        <label>Name</label>
        <input type="text" id="wi-name" required>
      </div>
      <div class="form-group">
        <label>Typ</label>
        <select id="wi-typ">
          <option value="gast">Gast</option>
          <option value="mitglied">Mitglied</option>
        </select>
      </div>
      <div class="btn-group">
        <button type="submit" class="btn btn-primary">Hinzufügen</button>
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
      </div>
    </form>
  `, () => {
    document.getElementById('walkin-form').onsubmit = async e => {
      e.preventDefault();
      try {
        await API.post(`/rounds/${roundId}/walkin`, {
          name: document.getElementById('wi-name').value,
          typ:  document.getElementById('wi-typ').value,
        });
        toast('Spieler hinzugefügt!', 'success');
        closeModal();
        const r = await API.get(`/rounds/${roundId}`);
        renderRoundView(r);
      } catch(err) { toast(err.message, 'error'); }
    };
  });
};

// Ghost modal
window.openGhostModal = function(roundId) {
  openModal(`
    <h2 style="margin-bottom:1rem">Ghost hinzufügen</h2>
    <p class="text-muted" style="margin-bottom:.75rem">Einen angemeldeten, noch nicht anwesenden Spieler als Ghost anlegen.</p>
    <input type="text" id="ghost-search" placeholder="Spieler suchen (optional)…" style="margin-bottom:.75rem">
    <div id="ghost-results"></div>
    <div class="btn-group" style="margin-top:.75rem">
      <button class="btn btn-warning" onclick="doAddGhost(${roundId},null)">Anonymen Ghost anlegen</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
    </div>
  `, async () => {
    let players = await API.get('/players');
    const res = document.getElementById('ghost-results');
    const renderList = (list) => {
      if (list.length === 0) { res.innerHTML = ''; return; }
      res.innerHTML = list.slice(0, 10).map(p => `
        <div class="flex gap-sm" style="margin-bottom:.4rem;align-items:center">
          <span class="flex-1">${esc(p.name)}</span>
          <button class="btn btn-warning btn-sm" onclick="doAddGhost(${roundId},${p.id})">Ghost anlegen</button>
        </div>
      `).join('');
    };
    document.getElementById('ghost-search').oninput = e => {
      const q = e.target.value.toLowerCase();
      renderList(q ? players.filter(p => p.name.toLowerCase().includes(q)) : []);
    };
  });
};

window.doAddGhost = async function(roundId, playerId) {
  try {
    await API.post(`/rounds/${roundId}/ghost`, { player_id: playerId });
    toast('Ghost angelegt!', 'success');
    closeModal();
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Claim ghost modal
window.openClaimModal = function(entryId, roundId) {
  openModal(`
    <h2 style="margin-bottom:1rem">Ghost abholen</h2>
    <p class="text-muted" style="margin-bottom:.75rem">Spieler auswählen, der diesen Ghost-Sitz übernimmt:</p>
    <input type="text" id="claim-search" placeholder="Spieler suchen…" style="margin-bottom:.75rem">
    <div id="claim-results"></div>
  `, async () => {
    let players = await API.get('/players');
    const res = document.getElementById('claim-results');
    const renderList = (list) => {
      if (list.length === 0) { res.innerHTML = '<p class="text-muted">Keine Spieler gefunden.</p>'; return; }
      res.innerHTML = list.slice(0, 15).map(p => `
        <div class="flex gap-sm" style="margin-bottom:.4rem;align-items:center">
          <span class="flex-1">${esc(p.name)}</span>
          <button class="btn btn-success btn-sm" onclick="doClaimGhost(${entryId},${roundId},${p.id})">Übernehmen</button>
        </div>
      `).join('');
    };
    renderList(players);
    document.getElementById('claim-search').oninput = e => {
      const q = e.target.value.toLowerCase();
      renderList(q ? players.filter(p => p.name.toLowerCase().includes(q)) : players);
    };
  });
};

window.doClaimGhost = async function(entryId, roundId, playerId) {
  try {
    await API.post(`/entries/${entryId}/claim`, { player_id: playerId });
    toast('Ghost übernommen!', 'success');
    closeModal();
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Eliminate
window.eliminateEntry = async function(entryId, roundId) {
  if (!confirm('Spieler wirklich ausscheiden?')) return;
  try {
    await API.post(`/entries/${entryId}/eliminate`);
    toast('Spieler ausgeschieden.', 'success');
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Move table modal
window.openMoveTableModal = function(entryId, roundId) {
  openModal(`
    <h2 style="margin-bottom:1rem">Tisch wechseln (MTT Balance)</h2>
    <div id="move-table-list"><p class="text-muted">Lade Tische…</p></div>
  `, async () => {
    const rnd = await API.get(`/rounds/${roundId}`);
    const list = document.getElementById('move-table-list');
    list.innerHTML = rnd.tables.map(t => `
      <div class="flex gap-sm" style="margin-bottom:.4rem;align-items:center">
        <span class="flex-1">Tisch ${t.nummer} (${t.entries.filter(e=>e.status==='SEATED').length} Spieler)</span>
        <button class="btn btn-primary btn-sm" onclick="doMoveTable(${entryId},${roundId},${t.id})">Hierher</button>
      </div>
    `).join('');
  });
};

window.doMoveTable = async function(entryId, roundId, tableId) {
  try {
    await API.post(`/entries/${entryId}/move-table`, { target_table_id: tableId });
    toast('Spieler umgesetzt!', 'success');
    closeModal();
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Remove entry
window.removeEntry = async function(entryId, roundId) {
  try {
    await API.delete(`/entries/${entryId}`);
    toast('Eintrag entfernt.', 'success');
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Ghost cutoff
window.openGhostCutoffConfirm = function(roundId) {
  openModal(`
    <h2 style="margin-bottom:1rem">Ghost-Cutoff (Ende Level 2)</h2>
    <p style="margin-bottom:1rem">Alle nicht abgeholten Ghosts werden entfernt und N pro Tisch eingefroren.</p>
    <div class="btn-group">
      <button class="btn btn-danger" onclick="doGhostCutoff(${roundId})">Cutoff durchführen</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
    </div>
  `);
};

window.doGhostCutoff = async function(roundId) {
  try {
    const res = await API.post(`/rounds/${roundId}/ghost-cutoff`);
    toast(`Cutoff: ${res.removed_ghosts} Ghost(s) entfernt, ${res.tables_frozen} Tisch(e) eingefroren.`, 'success');
    closeModal();
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Finish round
window.openFinishConfirm = function(roundId) {
  openModal(`
    <h2 style="margin-bottom:1rem">Runde abschließen</h2>
    <p style="margin-bottom:1rem">Die Runde wird abgeschlossen und Punkte berechnet. Letzter aktiver Spieler pro Tisch wird automatisch als Sieger (Platz 1) gesetzt.</p>
    <div class="btn-group">
      <button class="btn btn-danger" onclick="doFinishRound(${roundId})">Abschließen & Punkte vergeben</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
    </div>
  `);
};

window.doFinishRound = async function(roundId) {
  try {
    await API.post(`/rounds/${roundId}/finish`);
    toast('Runde abgeschlossen, Punkte berechnet!', 'success');
    closeModal();
    const r = await API.get(`/rounds/${roundId}`);
    renderRoundView(r);
  } catch(err) { toast(err.message, 'error'); }
};

// Balance suggestion
window.suggestBalance = async function(roundId) {
  try {
    const b = await API.get(`/rounds/${roundId}/balance`);
    openModal(`
      <h2 style="margin-bottom:1rem">MTT Balance Empfehlung</h2>
      <p>${esc(b.message)}</p>
      <p class="text-muted mt-sm">Wähle den Spieler (next Big Blind) am Quelltisch und versetz ihn manuell.</p>
      <button class="btn btn-ghost" style="margin-top:1rem" onclick="closeModal()">OK</button>
    `);
  } catch(err) { toast(err.message, 'error'); }
};

// Ranking select
async function viewRankingSelect() {
  render(`<p class="text-muted">Lade…</p>`);
  try {
    const seasons = await API.get('/seasons');
    render(`
      <h1 class="page-title">Rangliste</h1>
      <p class="text-muted" style="margin-bottom:1rem">Saison auswählen:</p>
      ${seasons.map(s => `
        <div class="card">
          <div class="flex gap-md" style="align-items:center">
            <div class="flex-1">
              <strong>${esc(s.bezeichnung)}</strong> ${typBadge(s.kategorie)} ${statusBadge(s.status)}
            </div>
            <a href="#/seasons/${s.id}/ranking" class="btn btn-primary btn-sm">Rangliste</a>
          </div>
        </div>
      `).join('')}
    `);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

// Season ranking view
async function viewSeasonRanking(seasonId) {
  render(`<p class="text-muted">Lade…</p>`);
  try {
    const data = await API.get(`/seasons/${seasonId}/ranking`);
    const s = data.season;
    const rows = data.rankings;
    render(`
      <h1 class="page-title">Rangliste – ${esc(s.bezeichnung)}</h1>
      <p class="page-subtitle">${typBadge(s.kategorie)} ${statusBadge(s.status)} &bull; ${rows.length} Spieler</p>
      <a href="#/seasons/${seasonId}" class="btn btn-ghost btn-sm" style="margin-bottom:1rem">← Zurück</a>
      <div class="card">
        <table class="data-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Spieler</th>
              <th>Punkte</th>
              <th>Ergebnisse</th>
              <th>Siege</th>
              <th>2. Plätze</th>
              <th>3. Plätze</th>
              <th>Beste Ergebnisse</th>
            </tr>
          </thead>
          <tbody>
            ${rows.map(r => `
              <tr class="${r.rank <= 5 ? 'rank-top5' : ''}">
                <td>${r.rank}${r.rank <= 5 ? ' 🏆' : ''}</td>
                <td>${esc(r.player_name)}</td>
                <td><strong>${r.saisonpunkte}</strong></td>
                <td>${r.n_results} (${r.k_results} gew.)</td>
                <td>${r.wins}</td>
                <td>${r.seconds}</td>
                <td>${r.thirds}</td>
                <td class="text-muted" style="font-size:.8rem">${r.results.slice(0,5).join(', ')}${r.results.length > 5 ? '…' : ''}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
      <p class="text-muted" style="font-size:.8rem;margin-top:.5rem">
        Public iframe: <code>/api/public/seasons/${s.id}/ranking.html</code>
      </p>
    `);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

// Player management (admin)
async function viewPlayers() {
  if (currentUser?.rolle !== 'admin') {
    render('<p class="danger-text">Kein Zugriff.</p>'); return;
  }
  render(`<p class="text-muted">Lade…</p>`);
  try {
    const players = await API.get('/players');
    render(`
      <h1 class="page-title">Spielerverwaltung</h1>
      <button class="btn btn-primary" style="margin-bottom:1rem" onclick="openAddPlayerModal()">+ Spieler anlegen</button>
      <div class="card">
        <table class="data-table">
          <thead><tr><th>Name</th><th>Typ</th><th></th></tr></thead>
          <tbody>
            ${players.map(p => `
              <tr>
                <td>${esc(p.name)}</td>
                <td>${p.typ}</td>
                <td>
                  <button class="btn btn-ghost btn-sm" onclick="openEditPlayerModal(${p.id},'${esc(p.name)}','${p.typ}')">Bearbeiten</button>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    `);
  } catch(err) { render(`<p class="danger-text">${esc(err.message)}</p>`); }
}

window.openAddPlayerModal = function() {
  openModal(`
    <h2 style="margin-bottom:1rem">Spieler anlegen</h2>
    <form id="add-player-form">
      <div class="form-group">
        <label>Name</label>
        <input type="text" id="pl-name" required>
      </div>
      <div class="form-group">
        <label>Typ</label>
        <select id="pl-typ">
          <option value="mitglied">Mitglied</option>
          <option value="gast">Gast</option>
        </select>
      </div>
      <div class="btn-group">
        <button type="submit" class="btn btn-primary">Anlegen</button>
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
      </div>
    </form>
  `, () => {
    document.getElementById('add-player-form').onsubmit = async e => {
      e.preventDefault();
      try {
        await API.post('/players', {
          name: document.getElementById('pl-name').value,
          typ:  document.getElementById('pl-typ').value,
        });
        toast('Spieler angelegt!', 'success');
        closeModal();
        viewPlayers();
      } catch(err) { toast(err.message, 'error'); }
    };
  });
};

window.openEditPlayerModal = function(id, name, typ) {
  openModal(`
    <h2 style="margin-bottom:1rem">Spieler bearbeiten</h2>
    <form id="edit-player-form">
      <div class="form-group">
        <label>Name</label>
        <input type="text" id="epl-name" value="${esc(name)}" required>
      </div>
      <div class="form-group">
        <label>Typ</label>
        <select id="epl-typ">
          <option value="mitglied" ${typ==='mitglied'?'selected':''}>Mitglied</option>
          <option value="gast" ${typ==='gast'?'selected':''}>Gast</option>
        </select>
      </div>
      <div class="btn-group">
        <button type="submit" class="btn btn-primary">Speichern</button>
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
      </div>
    </form>
  `, () => {
    document.getElementById('edit-player-form').onsubmit = async e => {
      e.preventDefault();
      try {
        await API.put(`/players/${id}`, {
          name: document.getElementById('epl-name').value,
          typ:  document.getElementById('epl-typ').value,
        });
        toast('Spieler gespeichert!', 'success');
        closeModal();
        viewPlayers();
      } catch(err) { toast(err.message, 'error'); }
    };
  });
};

// ── Utility ───────────────────────────────────────────────────────────────────
function esc(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
