# =============================================================================
# FILE: doctor_finder.py
# PURPOSE: Find nearby doctors/hospitals using OpenStreetMap Overpass API
#          100% FREE — No API key, no credit card, no registration needed.
#          Uses browser GPS to get location, then queries OpenStreetMap.
# =============================================================================

from flask import Blueprint, render_template_string

doctor_bp = Blueprint('doctor', __name__)

DOCTOR_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Find Nearby Doctors — Lung Disease Detector</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<style>
:root{
  --bg:#0a0f1a;--surface:#111827;--surface2:#1a2234;
  --border:#1e2d45;--border2:#243352;
  --accent:#3b82f6;--accent2:#60a5fa;
  --teal:#0d9488;--teal2:#14b8a6;
  --text:#e2e8f0;--muted:#64748b;--muted2:#94a3b8;
  --green:#10b981;--red:#ef4444;--amber:#f59e0b;
  --radius:14px;--radius-sm:10px;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;background:var(--bg);color:var(--text);
          font-family:'DM Sans',sans-serif;font-size:15px}
body{display:flex;flex-direction:column;min-height:100vh}

/* TOPBAR */
.topbar{display:flex;align-items:center;justify-content:space-between;
        padding:13px 24px;background:rgba(17,24,39,.95);
        border-bottom:1px solid var(--border);flex-shrink:0;z-index:100;position:relative}
.brand{display:flex;align-items:center;gap:11px}
.brand-icon{width:34px;height:34px;background:linear-gradient(135deg,#3b82f6,#0d9488);
            border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:17px}
.brand-name{font-family:'Instrument Serif',serif;font-size:19px;letter-spacing:-.3px}
.brand-sub{font-size:11px;color:var(--muted);font-weight:300}
.nav-links{display:flex;gap:8px}
.nav-link{font-size:12px;color:var(--muted2);text-decoration:none;
          padding:6px 12px;border:1px solid var(--border2);border-radius:7px;transition:all .2s}
.nav-link:hover{background:var(--surface2);color:var(--text)}
.nav-link.active{background:var(--accent);color:#fff;border-color:var(--accent)}

/* LAYOUT */
.page{display:flex;flex:1;overflow:hidden;height:calc(100vh - 57px)}

/* LEFT PANEL */
.left-panel{width:380px;flex-shrink:0;display:flex;flex-direction:column;
            border-right:1px solid var(--border);overflow:hidden}

/* Search controls */
.controls{padding:16px;border-bottom:1px solid var(--border);flex-shrink:0}
.controls-title{font-family:'Instrument Serif',serif;font-size:18px;margin-bottom:14px;
                display:flex;align-items:center;gap:8px}
.controls-title span{font-size:20px}

.filter-row{display:flex;gap:7px;margin-bottom:12px;flex-wrap:wrap}
.filter-btn{padding:5px 12px;border-radius:20px;border:1px solid var(--border2);
            background:var(--surface2);color:var(--muted2);font-size:12px;
            font-family:'DM Sans',sans-serif;cursor:pointer;transition:all .2s;font-weight:500}
.filter-btn:hover{border-color:var(--accent);color:var(--text)}
.filter-btn.active{background:var(--accent);color:#fff;border-color:var(--accent)}

.radius-row{display:flex;align-items:center;gap:10px;margin-bottom:12px}
.radius-row label{font-size:12px;color:var(--muted2);white-space:nowrap}
.radius-row select{flex:1;background:var(--surface2);border:1px solid var(--border2);
                   color:var(--text);border-radius:7px;padding:6px 10px;
                   font-size:13px;font-family:'DM Sans',sans-serif;outline:none}

.locate-btn{width:100%;padding:11px;background:var(--accent);color:#fff;
            border:none;border-radius:9px;font-size:14px;font-weight:500;
            font-family:'DM Sans',sans-serif;cursor:pointer;
            display:flex;align-items:center;justify-content:center;gap:8px;
            transition:all .2s}
.locate-btn:hover{background:var(--accent2);transform:translateY(-1px)}
.locate-btn:disabled{opacity:.5;cursor:not-allowed;transform:none}

/* Status */
#status-bar{padding:10px 16px;background:var(--surface2);border-bottom:1px solid var(--border);
            font-size:12px;color:var(--muted2);display:none;flex-shrink:0;
            display:flex;align-items:center;gap:7px}
.spinner-sm{width:13px;height:13px;border:2px solid rgba(88,166,255,.2);
            border-top-color:var(--accent);border-radius:50%;
            animation:spin .7s linear infinite;flex-shrink:0}
@keyframes spin{to{transform:rotate(360deg)}}

/* Results list */
#results-count{padding:10px 16px;font-size:12px;color:var(--muted);
               border-bottom:1px solid var(--border);flex-shrink:0}
#results-list{flex:1;overflow-y:auto;padding:10px}
#results-list::-webkit-scrollbar{width:4px}
#results-list::-webkit-scrollbar-thumb{background:var(--border2);border-radius:2px}

/* Doctor card */
.doctor-card{background:var(--surface);border:1px solid var(--border);
             border-radius:var(--radius-sm);padding:13px 14px;margin-bottom:8px;
             cursor:pointer;transition:all .2s;position:relative}
.doctor-card:hover,.doctor-card.selected{border-color:var(--accent);
  background:rgba(59,130,246,.05)}
.doctor-card.selected{border-left:3px solid var(--accent)}
.dc-top{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;margin-bottom:6px}
.dc-name{font-size:14px;font-weight:500;color:var(--text);line-height:1.3}
.dc-type-badge{font-size:10px;font-weight:600;padding:2px 8px;border-radius:10px;
               white-space:nowrap;flex-shrink:0}
.badge-hospital{background:rgba(239,68,68,.15);color:#fca5a5;border:1px solid rgba(239,68,68,.3)}
.badge-clinic{background:rgba(59,130,246,.15);color:#93c5fd;border:1px solid rgba(59,130,246,.3)}
.badge-doctor{background:rgba(16,185,129,.15);color:#6ee7b7;border:1px solid rgba(16,185,129,.3)}
.badge-pharmacy{background:rgba(245,158,11,.15);color:#fcd34d;border:1px solid rgba(245,158,11,.3)}
.dc-addr{font-size:12px;color:var(--muted2);margin-bottom:6px;line-height:1.5}
.dc-meta{display:flex;align-items:center;gap:10px;font-size:11px;color:var(--muted)}
.dc-dist{color:var(--accent2);font-weight:500}
.dc-actions{display:flex;gap:6px;margin-top:9px}
.dc-btn{flex:1;padding:6px;border-radius:7px;border:1px solid var(--border2);
        background:transparent;color:var(--muted2);font-size:11px;font-weight:500;
        font-family:'DM Sans',sans-serif;cursor:pointer;transition:all .2s;
        display:flex;align-items:center;justify-content:center;gap:4px}
.dc-btn:hover{border-color:var(--accent);color:var(--accent)}
.dc-btn.primary{background:var(--accent);color:#fff;border-color:var(--accent)}
.dc-btn.primary:hover{background:var(--accent2)}

/* Empty / error states */
.state-box{display:flex;flex-direction:column;align-items:center;justify-content:center;
           text-align:center;padding:40px 20px;gap:12px;color:var(--muted)}
.state-icon{font-size:40px;opacity:.4}
.state-title{font-size:15px;color:var(--muted2)}
.state-desc{font-size:13px;line-height:1.6;max-width:260px}

/* MAP */
#map{flex:1;z-index:1}
.leaflet-popup-content-wrapper{background:var(--surface)!important;
  border:1px solid var(--border2)!important;border-radius:10px!important;
  color:var(--text)!important;box-shadow:0 8px 24px rgba(0,0,0,.4)!important}
.leaflet-popup-tip{background:var(--surface)!important}
.leaflet-popup-content{color:var(--text)!important;font-family:'DM Sans',sans-serif!important;
  font-size:13px!important;margin:10px 14px!important;line-height:1.6!important}
.leaflet-popup-content strong{color:var(--accent2)!important}
.popup-directions{display:inline-block;margin-top:8px;padding:5px 12px;
  background:var(--accent);color:#fff;border-radius:6px;font-size:12px;
  text-decoration:none;font-weight:500}

/* Emergency strip */
.emergency-strip{background:rgba(239,68,68,.1);border-top:1px solid rgba(239,68,68,.3);
                 padding:10px 16px;display:flex;align-items:center;gap:10px;flex-shrink:0}
.emergency-strip .em-icon{font-size:18px;flex-shrink:0}
.emergency-strip p{font-size:12px;color:#fca5a5;line-height:1.5}
.emergency-strip strong{color:#f87171}

@media(max-width:700px){
  .left-panel{width:100%;height:50vh}
  .page{flex-direction:column}
  #map{height:50vh}
}
</style>
</head>
<body>

<!-- TOPBAR -->
<div class="topbar">
  <div class="brand">
    <div class="brand-icon">🫁</div>
    <div>
      <div class="brand-name">Lung Disease Detector</div>
      <div class="brand-sub">Find Nearby Doctors</div>
    </div>
  </div>
  <div class="nav-links">
    <a href="/" class="nav-link">← Detector</a>
    <a href="/chatbot" class="nav-link">💬 MedBot</a>
    <a href="/find-doctors" class="nav-link active">📍 Find Doctors</a>
  </div>
</div>

<!-- MAIN PAGE -->
<div class="page">

  <!-- LEFT PANEL -->
  <div class="left-panel">

    <!-- Controls -->
    <div class="controls">
      <div class="controls-title"><span>📍</span> Find Nearby Doctors</div>

      <!-- Type filter -->
      <div class="filter-row">
        <button class="filter-btn active" data-type="all" onclick="setFilter('all',this)">All</button>
        <button class="filter-btn" data-type="hospital" onclick="setFilter('hospital',this)">🏥 Hospital</button>
        <button class="filter-btn" data-type="clinic" onclick="setFilter('clinic',this)">🩺 Clinic</button>
        <button class="filter-btn" data-type="doctor" onclick="setFilter('doctor',this)">👨‍⚕️ Doctor</button>
        <button class="filter-btn" data-type="pharmacy" onclick="setFilter('pharmacy',this)">💊 Pharmacy</button>
      </div>

      <!-- Radius -->
      <div class="radius-row">
        <label>Search radius:</label>
        <select id="radius-select" onchange="radiusChanged()">
          <option value="1000">1 km</option>
          <option value="2000" selected>2 km</option>
          <option value="5000">5 km</option>
          <option value="10000">10 km</option>
        </select>
      </div>

      <!-- Locate button -->
      <button class="locate-btn" id="locate-btn" onclick="getLocation()">
        <span id="locate-icon">📡</span>
        <span id="locate-text">Use My Location</span>
      </button>
    </div>

    <!-- Status bar -->
    <div id="status-bar" style="display:flex">
      <div class="spinner-sm" id="status-spinner" style="display:none"></div>
      <span id="status-text">Click "Use My Location" to find doctors near you</span>
    </div>

    <!-- Results count -->
    <div id="results-count" style="display:none"></div>

    <!-- Results list -->
    <div id="results-list">
      <div class="state-box" id="empty-state">
        <div class="state-icon">🗺️</div>
        <div class="state-title">No results yet</div>
        <div class="state-desc">Click "Use My Location" to find hospitals, clinics, and doctors near you.</div>
      </div>
    </div>

    <!-- Emergency strip -->
    <div class="emergency-strip">
      <div class="em-icon">🚨</div>
      <p><strong>Emergency?</strong> Call <strong>108</strong> (India ambulance) or go to the nearest hospital immediately. Do not wait.</p>
    </div>

  </div>

  <!-- MAP -->
  <div id="map"></div>

</div>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
// ── State ──
let map, userMarker, userLat, userLng;
let allResults = [], filteredResults = [];
let currentFilter = 'all';
let currentRadius = 2000;
let markers = [];
let selectedCard = null;

// ── Init map (default center = India) ──
function initMap() {
  map = L.map('map', { zoomControl: true }).setView([20.5937, 78.9629], 5);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© <a href="https://openstreetmap.org">OpenStreetMap</a>',
    maxZoom: 19
  }).addTo(map);
}
initMap();

// ── Filter buttons ──
function setFilter(type, btn) {
  currentFilter = type;
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  applyFilter();
}

function radiusChanged() {
  currentRadius = parseInt(document.getElementById('radius-select').value);
  if (userLat && userLng) searchNearby(userLat, userLng);
}

// ── Get user GPS location ──
function getLocation() {
  if (!navigator.geolocation) {
    setStatus('Geolocation is not supported by your browser.', false);
    return;
  }
  setStatus('Getting your location...', true);
  document.getElementById('locate-btn').disabled = true;
  document.getElementById('locate-text').textContent = 'Locating...';

  navigator.geolocation.getCurrentPosition(
    pos => {
      userLat = pos.coords.latitude;
      userLng = pos.coords.longitude;
      onLocationFound(userLat, userLng);
    },
    err => {
      document.getElementById('locate-btn').disabled = false;
      document.getElementById('locate-text').textContent = 'Use My Location';
      const msgs = {
        1: 'Location access denied. Please allow location in browser settings.',
        2: 'Location unavailable. Check your GPS/network.',
        3: 'Location request timed out. Please try again.'
      };
      setStatus(msgs[err.code] || 'Could not get location.', false);
    },
    { timeout: 15000, enableHighAccuracy: true }
  );
}

// ── Location found ──
function onLocationFound(lat, lng) {
  // Place user marker
  if (userMarker) map.removeLayer(userMarker);
  const userIcon = L.divIcon({
    html: `<div style="width:16px;height:16px;background:#3b82f6;border:3px solid #fff;
                border-radius:50%;box-shadow:0 0 0 4px rgba(59,130,246,.3)"></div>`,
    iconSize: [16,16], iconAnchor: [8,8], className:''
  });
  userMarker = L.marker([lat, lng], {icon: userIcon}).addTo(map);
  userMarker.bindPopup('<strong>📍 Your Location</strong>').openPopup();

  // Draw radius circle
  if (window.radiusCircle) map.removeLayer(window.radiusCircle);
  window.radiusCircle = L.circle([lat, lng], {
    radius: currentRadius,
    color: '#3b82f6', fillColor: '#3b82f6',
    fillOpacity: 0.05, weight: 1, dashArray: '6,4'
  }).addTo(map);

  map.setView([lat, lng], getZoomForRadius(currentRadius));
  searchNearby(lat, lng);
}

function getZoomForRadius(r) {
  if (r <= 1000) return 15;
  if (r <= 2000) return 14;
  if (r <= 5000) return 13;
  return 12;
}

// ── Query OpenStreetMap Overpass API (FREE, no key needed) ──
async function searchNearby(lat, lng) {
  setStatus('Searching for doctors and hospitals...', true);
  clearMarkers();

  // Overpass QL query — searches for hospitals, clinics, doctors, pharmacies
  const r = currentRadius;
  const query = `
    [out:json][timeout:25];
    (
      node["amenity"="hospital"](around:${r},${lat},${lng});
      way["amenity"="hospital"](around:${r},${lat},${lng});
      node["amenity"="clinic"](around:${r},${lat},${lng});
      way["amenity"="clinic"](around:${r},${lat},${lng});
      node["amenity"="doctors"](around:${r},${lat},${lng});
      way["amenity"="doctors"](around:${r},${lat},${lng});
      node["amenity"="pharmacy"](around:${r},${lat},${lng});
      way["amenity"="pharmacy"](around:${r},${lat},${lng});
      node["healthcare"="hospital"](around:${r},${lat},${lng});
      node["healthcare"="clinic"](around:${r},${lat},${lng});
      node["healthcare"="doctor"](around:${r},${lat},${lng});
      node["healthcare"="pharmacy"](around:${r},${lat},${lng});
    );
    out center;
  `;

  try {
    const resp = await fetch('https://overpass-api.de/api/interpreter', {
      method: 'POST',
      body: 'data=' + encodeURIComponent(query)
    });
    const data = await resp.json();
    processResults(data.elements, lat, lng);
  } catch(e) {
    setStatus('Search failed. Check your internet connection.', false);
    document.getElementById('locate-btn').disabled = false;
    document.getElementById('locate-text').textContent = 'Try Again';
  }
}

// ── Process results ──
function processResults(elements, userLat, userLng) {
  // Deduplicate and extract
  const seen = new Set();
  allResults = [];

  elements.forEach(el => {
    const elLat = el.lat || el.center?.lat;
    const elLng = el.lon || el.center?.lon;
    if (!elLat || !elLng) return;

    const name = el.tags?.name || el.tags?.['name:en'] || 'Unnamed Facility';
    const key  = `${elLat.toFixed(4)},${elLng.toFixed(4)},${name}`;
    if (seen.has(key)) return;
    seen.add(key);

    const amenity    = el.tags?.amenity || el.tags?.healthcare || '';
    const type       = getType(amenity);
    const dist       = haversine(userLat, userLng, elLat, elLng);
    const phone      = el.tags?.phone || el.tags?.['contact:phone'] || '';
    const opening    = el.tags?.opening_hours || '';
    const specialty  = el.tags?.healthcare_speciality || el.tags?.speciality || '';
    const street     = el.tags?.['addr:street'] || '';
    const housenr    = el.tags?.['addr:housenumber'] || '';
    const city       = el.tags?.['addr:city'] || '';
    const address    = [housenr, street, city].filter(Boolean).join(', ') || 'Address not listed';

    allResults.push({ name, type, lat: elLat, lng: elLng, dist,
                      phone, opening, specialty, address });
  });

  // Sort by distance
  allResults.sort((a,b) => a.dist - b.dist);
  applyFilter();

  document.getElementById('locate-btn').disabled = false;
  document.getElementById('locate-text').textContent = 'Update Location';
}

function getType(amenity) {
  if (amenity.includes('hospital')) return 'hospital';
  if (amenity.includes('clinic'))   return 'clinic';
  if (amenity.includes('doctor') || amenity === 'doctors') return 'doctor';
  if (amenity.includes('pharmac'))  return 'pharmacy';
  return 'clinic';
}

// ── Apply filter ──
function applyFilter() {
  filteredResults = currentFilter === 'all'
    ? allResults
    : allResults.filter(r => r.type === currentFilter);

  renderList(filteredResults);
  renderMarkers(filteredResults);

  const count = filteredResults.length;
  const total = allResults.length;
  const rc    = document.getElementById('results-count');
  rc.style.display = 'block';
  rc.textContent   = count > 0
    ? `${count} result${count>1?'s':''} found within ${currentRadius/1000}km${currentFilter!=='all'?' (filtered)':''}`
    : `No ${currentFilter === 'all' ? 'facilities' : currentFilter+'s'} found in this area`;

  setStatus(`Found ${total} total facilities near you`, false);
}

// ── Render results list ──
function renderList(results) {
  const list = document.getElementById('results-list');
  const empty = document.getElementById('empty-state');
  if (empty) empty.remove();
  list.innerHTML = '';

  if (results.length === 0) {
    list.innerHTML = `<div class="state-box">
      <div class="state-icon">🔍</div>
      <div class="state-title">No results found</div>
      <div class="state-desc">Try increasing the search radius or selecting a different filter.</div>
    </div>`;
    return;
  }

  results.forEach((r, i) => {
    const card = document.createElement('div');
    card.className = 'doctor-card';
    card.id = `card-${i}`;

    const typeLabels = {hospital:'🏥 Hospital', clinic:'🩺 Clinic',
                        doctor:'👨‍⚕️ Doctor', pharmacy:'💊 Pharmacy'};
    const badgeClass = {hospital:'badge-hospital', clinic:'badge-clinic',
                        doctor:'badge-doctor', pharmacy:'badge-pharmacy'};

    const distStr = r.dist < 1 ? `${Math.round(r.dist*1000)}m away`
                                : `${r.dist.toFixed(1)}km away`;
    const mapsUrl = `https://www.google.com/maps/dir/?api=1&destination=${r.lat},${r.lng}`;
    const osmUrl  = `https://www.openstreetmap.org/?mlat=${r.lat}&mlon=${r.lng}#map=17/${r.lat}/${r.lng}`;

    card.innerHTML = `
      <div class="dc-top">
        <div class="dc-name">${r.name}</div>
        <span class="dc-type-badge ${badgeClass[r.type]}">${typeLabels[r.type]}</span>
      </div>
      <div class="dc-addr">📍 ${r.address}</div>
      <div class="dc-meta">
        <span class="dc-dist">📏 ${distStr}</span>
        ${r.phone ? `<span>📞 ${r.phone}</span>` : ''}
        ${r.opening ? `<span>🕐 ${r.opening.substring(0,30)}</span>` : ''}
      </div>
      <div class="dc-actions">
        <button class="dc-btn primary" onclick="openDirections('${mapsUrl}')">🗺️ Directions</button>
        <button class="dc-btn" onclick="focusOnMap(${r.lat},${r.lng},${i})">📌 On Map</button>
        ${r.phone ? `<button class="dc-btn" onclick="callDoctor('${r.phone}')">📞 Call</button>` : ''}
      </div>`;

    card.onclick = (e) => {
      if (e.target.tagName === 'BUTTON') return;
      focusOnMap(r.lat, r.lng, i);
    };
    list.appendChild(card);
  });
}

// ── Render map markers ──
function renderMarkers(results) {
  clearMarkers();
  results.forEach((r, i) => {
    const colors = {hospital:'#ef4444', clinic:'#3b82f6', doctor:'#10b981', pharmacy:'#f59e0b'};
    const icons  = {hospital:'🏥', clinic:'🩺', doctor:'👨‍⚕️', pharmacy:'💊'};
    const color  = colors[r.type] || '#3b82f6';
    const icon   = icons[r.type] || '📍';

    const markerIcon = L.divIcon({
      html: `<div style="width:32px;height:32px;background:${color};border:2px solid #fff;
                  border-radius:50%;display:flex;align-items:center;justify-content:center;
                  font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,.4);cursor:pointer">${icon}</div>`,
      iconSize:[32,32], iconAnchor:[16,16], className:''
    });

    const distStr = r.dist < 1 ? `${Math.round(r.dist*1000)}m away`
                                : `${r.dist.toFixed(1)}km away`;
    const mapsUrl = `https://www.google.com/maps/dir/?api=1&destination=${r.lat},${r.lng}`;

    const marker = L.marker([r.lat, r.lng], {icon: markerIcon}).addTo(map);
    marker.bindPopup(`
      <strong>${r.name}</strong><br>
      📍 ${r.address}<br>
      📏 ${distStr}
      ${r.phone ? '<br>📞 '+r.phone : ''}
      <br><a class="popup-directions" href="${mapsUrl}" target="_blank">🗺️ Get Directions</a>
    `);
    marker.on('click', () => scrollToCard(i));
    markers.push(marker);
  });
}

function clearMarkers() {
  markers.forEach(m => map.removeLayer(m));
  markers = [];
}

// ── Focus on map ──
function focusOnMap(lat, lng, idx) {
  map.setView([lat, lng], 16);
  if (markers[idx]) markers[idx].openPopup();
  scrollToCard(idx);

  // Highlight card
  document.querySelectorAll('.doctor-card').forEach(c => c.classList.remove('selected'));
  const card = document.getElementById(`card-${idx}`);
  if (card) card.classList.add('selected');
}

function scrollToCard(idx) {
  const card = document.getElementById(`card-${idx}`);
  if (card) card.scrollIntoView({behavior:'smooth', block:'nearest'});
}

// ── Actions ──
function openDirections(url) { window.open(url, '_blank'); }
function callDoctor(phone)   { window.location.href = 'tel:' + phone; }

// ── Status bar ──
function setStatus(msg, loading) {
  const bar     = document.getElementById('status-bar');
  const spinner = document.getElementById('status-spinner');
  const text    = document.getElementById('status-text');
  bar.style.display   = 'flex';
  spinner.style.display = loading ? 'block' : 'none';
  text.textContent    = msg;
}

// ── Haversine distance (km) ──
function haversine(lat1, lon1, lat2, lon2) {
  const R = 6371;
  const dLat = (lat2-lat1)*Math.PI/180;
  const dLon = (lon2-lon1)*Math.PI/180;
  const a = Math.sin(dLat/2)**2 +
            Math.cos(lat1*Math.PI/180)*Math.cos(lat2*Math.PI/180)*Math.sin(dLon/2)**2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
}
</script>
</body>
</html>"""


@doctor_bp.route('/find-doctors')
def find_doctors():
    return render_template_string(DOCTOR_HTML)
    