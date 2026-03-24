# =============================================================================
# FILE: dashboard.py
# PURPOSE: Personalized patient dashboard — shows scan history, charts, stats
#          Routes: /dashboard  /api/my-history  /api/my-stats  /delete-scan/<id>
# =============================================================================

from flask import Blueprint, render_template_string, jsonify, request, redirect, url_for
from flask_login import login_required, current_user
from database import db, Diagnosis
from datetime import datetime

dashboard_bp = Blueprint('dashboard', __name__)

# =============================================================================
# DASHBOARD HTML — full personalized page
# =============================================================================

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>My Dashboard — Lung Disease Detector</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=DM+Sans:wght@300;400;500&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
:root{--bg:#0d1117;--surface:#161b22;--surface2:#1c2330;--border:#30363d;
      --accent:#58a6ff;--text:#e6edf3;--muted:#7d8590;--danger:#f85149;
      --success:#3fb950;--teal:#14b8a6;--radius:14px}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:'DM Sans',sans-serif;
     font-size:15px;min-height:100vh}

/* TOPBAR */
.topbar{display:flex;align-items:center;justify-content:space-between;
        padding:13px 28px;background:var(--surface);border-bottom:1px solid var(--border);
        position:sticky;top:0;z-index:100}
.brand{display:flex;align-items:center;gap:10px}
.brand-icon{font-size:22px}
.brand-name{font-family:'DM Serif Display',serif;font-size:20px;
            background:linear-gradient(135deg,#e6edf3,#58a6ff);
            -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text}
.nav{display:flex;align-items:center;gap:8px}
.nav a{font-size:12px;color:var(--muted);text-decoration:none;
       padding:6px 12px;border:1px solid var(--border);border-radius:7px;transition:all .2s}
.nav a:hover{background:var(--surface2);color:var(--text)}
.nav a.active{background:var(--accent);color:#0d1117;border-color:var(--accent);font-weight:500}
.user-badge{display:flex;align-items:center;gap:8px;padding:6px 12px;
            background:var(--surface2);border:1px solid var(--border);border-radius:8px;font-size:13px}
.user-avatar{width:28px;height:28px;border-radius:50%;background:var(--accent);
             display:flex;align-items:center;justify-content:center;
             font-size:12px;font-weight:600;color:#0d1117}

/* PAGE */
.page{max-width:1100px;margin:0 auto;padding:28px 24px 60px}
.page-title{font-family:'DM Serif Display',serif;font-size:28px;font-weight:400;
            margin-bottom:6px}
.page-sub{font-size:14px;color:var(--muted);margin-bottom:28px}

/* STAT CARDS */
.stats-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:28px}
@media(max-width:700px){.stats-grid{grid-template-columns:repeat(2,1fr)}}
.stat-card{background:var(--surface);border:1px solid var(--border);
           border-radius:var(--radius);padding:18px 20px}
.stat-label{font-size:11px;font-weight:600;letter-spacing:1.5px;
            text-transform:uppercase;color:var(--muted);margin-bottom:8px}
.stat-value{font-size:28px;font-weight:500;color:var(--text);line-height:1}
.stat-sub{font-size:12px;color:var(--muted);margin-top:4px}

/* CHARTS ROW */
.charts-row{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:28px}
@media(max-width:700px){.charts-row{grid-template-columns:1fr}}
.chart-card{background:var(--surface);border:1px solid var(--border);
            border-radius:var(--radius);padding:20px}
.chart-title{font-size:12px;font-weight:600;letter-spacing:1.5px;
             text-transform:uppercase;color:var(--muted);margin-bottom:16px}
.chart-wrap{position:relative;height:220px}

/* HISTORY TABLE */
.history-card{background:var(--surface);border:1px solid var(--border);
              border-radius:var(--radius);padding:20px}
.history-header{display:flex;align-items:center;justify-content:space-between;
                margin-bottom:16px}
.history-title{font-size:12px;font-weight:600;letter-spacing:1.5px;
               text-transform:uppercase;color:var(--muted)}
.search-input{background:var(--surface2);border:1px solid var(--border);color:var(--text);
              border-radius:7px;padding:6px 12px;font-size:13px;
              font-family:'DM Sans',sans-serif;outline:none;width:200px;transition:border .2s}
.search-input:focus{border-color:var(--accent)}
.search-input::placeholder{color:var(--muted)}

table{width:100%;border-collapse:collapse;font-size:13px}
thead th{text-align:left;padding:8px 12px;color:var(--muted);font-weight:500;
         font-size:11px;letter-spacing:1px;text-transform:uppercase;
         border-bottom:1px solid var(--border)}
tbody tr{border-bottom:1px solid var(--border);transition:background .15s}
tbody tr:last-child{border-bottom:none}
tbody tr:hover{background:var(--surface2)}
tbody td{padding:11px 12px;vertical-align:middle}
.disease-badge{display:inline-flex;align-items:center;gap:5px;padding:3px 10px;
               border-radius:12px;font-size:11px;font-weight:500}
.conf-bar{height:4px;background:var(--surface2);border-radius:2px;
          margin-top:3px;overflow:hidden;width:80px}
.conf-fill{height:100%;border-radius:2px;transition:width .4s}
.action-btn{padding:4px 10px;border-radius:6px;border:1px solid var(--border);
            background:transparent;color:var(--muted);font-size:11px;cursor:pointer;
            font-family:'DM Sans',sans-serif;transition:all .2s}
.action-btn:hover{border-color:var(--danger);color:var(--danger)}
.action-btn.view:hover{border-color:var(--accent);color:var(--accent)}
.empty-state{text-align:center;padding:48px 20px;color:var(--muted)}
.empty-state .big{font-size:40px;opacity:.3;margin-bottom:12px}
.empty-state p{font-size:14px;line-height:1.6}
.empty-state a{color:var(--accent);text-decoration:none}

/* DISEASE COLORS */
.d-bp{background:rgba(231,76,60,.15);color:#fca5a5}
.d-vp{background:rgba(41,128,185,.15);color:#93c5fd}
.d-cv{background:rgba(230,126,34,.15);color:#fcd34d}
.d-tb{background:rgba(142,68,173,.15);color:#d8b4fe}
.d-nm{background:rgba(39,174,96,.15);color:#86efac}

/* NO DATA */
.no-data{display:flex;flex-direction:column;align-items:center;justify-content:center;
         height:180px;color:var(--muted);font-size:13px;gap:8px}
</style>
</head>
<body>

<!-- TOPBAR -->
<div class="topbar">
  <div class="brand">
    <span class="brand-icon">🫁</span>
    <span class="brand-name">Lung Disease Detector</span>
  </div>
  <div class="nav">
    <a href="/">🔬 Analyse</a>
    <a href="/chatbot">💬 MedBot</a>
    <a href="/find-doctors">📍 Find Doctors</a>
    <a href="/dashboard" class="active">📊 Dashboard</a>
  </div>
  <div style="display:flex;align-items:center;gap:10px">
    <div class="user-badge">
      <div class="user-avatar" id="user-initials">?</div>
      <span id="user-name-display">Loading...</span>
    </div>
    <a href="/logout" style="font-size:12px;color:var(--muted);text-decoration:none;
       padding:6px 10px;border:1px solid var(--border);border-radius:7px">Sign out</a>
  </div>
</div>

<!-- PAGE CONTENT -->
<div class="page">
  <div class="page-title">My Dashboard</div>
  <div class="page-sub" id="page-sub">Loading your personal scan history...</div>

  <!-- STAT CARDS -->
  <div class="stats-grid">
    <div class="stat-card">
      <div class="stat-label">Total Scans</div>
      <div class="stat-value" id="stat-total">—</div>
      <div class="stat-sub">X-rays analysed</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Most Common</div>
      <div class="stat-value" style="font-size:16px;padding-top:6px" id="stat-common">—</div>
      <div class="stat-sub">Top diagnosis</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Avg Confidence</div>
      <div class="stat-value" id="stat-conf">—</div>
      <div class="stat-sub">Model certainty</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Last Scan</div>
      <div class="stat-value" style="font-size:15px;padding-top:6px" id="stat-last">—</div>
      <div class="stat-sub">Most recent</div>
    </div>
  </div>

  <!-- CHARTS -->
  <div class="charts-row">
    <div class="chart-card">
      <div class="chart-title">Disease Distribution</div>
      <div class="chart-wrap">
        <canvas id="pie-chart"></canvas>
        <div class="no-data" id="pie-nodata" style="display:none">No scans yet</div>
      </div>
    </div>
    <div class="chart-card">
      <div class="chart-title">Confidence Score Over Time</div>
      <div class="chart-wrap">
        <canvas id="line-chart"></canvas>
        <div class="no-data" id="line-nodata" style="display:none">No scans yet</div>
      </div>
    </div>
  </div>

  <!-- HISTORY TABLE -->
  <div class="history-card">
    <div class="history-header">
      <div class="history-title">Scan History</div>
      <input type="text" class="search-input" placeholder="Search disease..."
             oninput="filterTable(this.value)">
    </div>
    <div id="table-wrap">
      <div class="empty-state">
        <div class="big">📋</div>
        <p>Loading your scan history...</p>
      </div>
    </div>
  </div>
</div>

<script>
const DISEASE_COLORS = {
  'Bacterial_Pneumonia' : {badge:'d-bp', bar:'#e74c3c', chart:'rgba(231,76,60,.8)'},
  'Viral_Pneumonia'     : {badge:'d-vp', bar:'#2980b9', chart:'rgba(41,128,185,.8)'},
  'Corona_Virus_Disease': {badge:'d-cv', bar:'#e67e22', chart:'rgba(230,126,34,.8)'},
  'Tuberculosis'        : {badge:'d-tb', bar:'#8e44ad', chart:'rgba(142,68,173,.8)'},
  'Normal'              : {badge:'d-nm', bar:'#27ae60', chart:'rgba(39,174,96,.8)'},
};

let allScans = [];
let pieChart, lineChart;

// ── Load all data on page load ──
async function loadDashboard() {
  try {
    const [statsRes, histRes] = await Promise.all([
      fetch('/api/my-stats'),
      fetch('/api/my-history')
    ]);
    const stats   = await statsRes.json();
    const history = await histRes.json();
    allScans      = history.scans || [];

    renderStats(stats);
    renderCharts(allScans);
    renderTable(allScans);

    document.getElementById('user-name-display').textContent = stats.user_name || 'User';
    const initials = (stats.user_name || 'U').split(' ').map(w=>w[0]).join('').toUpperCase().slice(0,2);
    document.getElementById('user-initials').textContent = initials;
    document.getElementById('page-sub').textContent =
      `Welcome back, ${stats.user_name}! Here is your personal scan history.`;

  } catch(e) {
    document.getElementById('page-sub').textContent = 'Error loading data. Please refresh.';
  }
}

// ── Stats cards ──
function renderStats(s) {
  document.getElementById('stat-total').textContent  = s.total_scans ?? '0';
  document.getElementById('stat-common').textContent = (s.most_common || 'N/A').replace(/_/g,' ');
  document.getElementById('stat-conf').textContent   = s.avg_confidence ? s.avg_confidence.toFixed(1)+'%' : '—';
  document.getElementById('stat-last').textContent   = s.last_scan || 'No scans yet';
}

// ── Charts ──
function renderCharts(scans) {
  // PIE CHART — disease distribution
  const counts = {};
  scans.forEach(s => { counts[s.disease] = (counts[s.disease]||0)+1; });
  const pieLabels = Object.keys(counts).map(d => d.replace(/_/g,' '));
  const pieData   = Object.values(counts);
  const pieColors = Object.keys(counts).map(d => (DISEASE_COLORS[d]||{chart:'#58a6ff'}).chart);

  if (pieData.length === 0) {
    document.getElementById('pie-nodata').style.display = 'flex';
    document.getElementById('pie-chart').style.display  = 'none';
  } else {
    pieChart = new Chart(document.getElementById('pie-chart'), {
      type: 'doughnut',
      data: { labels: pieLabels, datasets: [{ data: pieData, backgroundColor: pieColors, borderWidth:0 }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: {
          legend: { position:'right', labels: { color:'#7d8590', font:{size:11}, padding:12,
                    boxWidth:12, usePointStyle:true } }
        }
      }
    });
  }

  // LINE CHART — confidence over time
  if (scans.length === 0) {
    document.getElementById('line-nodata').style.display = 'flex';
    document.getElementById('line-chart').style.display  = 'none';
  } else {
    const sorted = [...scans].sort((a,b) => new Date(a.scanned_at) - new Date(b.scanned_at));
    const labels = sorted.map(s => s.scanned_at.split(',')[0]);
    const confs  = sorted.map(s => s.confidence);
    const bgs    = sorted.map(s => (DISEASE_COLORS[s.disease]||{chart:'#58a6ff'}).chart);

    lineChart = new Chart(document.getElementById('line-chart'), {
      type: 'line',
      data: {
        labels,
        datasets: [{
          label: 'Confidence %',
          data: confs,
          borderColor: '#58a6ff',
          backgroundColor: 'rgba(88,166,255,.08)',
          pointBackgroundColor: bgs,
          pointRadius: 5,
          pointHoverRadius: 7,
          fill: true,
          tension: 0.35,
          borderWidth: 2,
        }]
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { min:0, max:100, ticks:{ color:'#7d8590', callback: v => v+'%' },
               grid:{ color:'rgba(48,54,61,.6)' } },
          x: { ticks:{ color:'#7d8590', maxRotation:45, font:{size:10} },
               grid:{ color:'rgba(48,54,61,.6)' } }
        }
      }
    });
  }
}

// ── Table ──
function renderTable(scans) {
  const wrap = document.getElementById('table-wrap');
  if (scans.length === 0) {
    wrap.innerHTML = `<div class="empty-state">
      <div class="big">🫁</div>
      <p>No scans yet. <a href="/">Upload your first X-ray</a> to see your history here.</p>
    </div>`;
    return;
  }

  const rows = scans.map(s => {
    const col  = DISEASE_COLORS[s.disease] || {badge:'d-nm', bar:'#58a6ff'};
    const conf = Math.round(s.confidence);
    return `<tr data-disease="${s.display_name.toLowerCase()}">
      <td><span class="disease-badge ${col.badge}">${s.display_name}</span></td>
      <td>
        <span style="font-weight:500">${conf}%</span>
        <div class="conf-bar"><div class="conf-fill" style="width:${conf}%;background:${col.bar}"></div></div>
      </td>
      <td style="color:var(--muted)">${s.patient_name}</td>
      <td style="color:var(--muted)">${s.patient_age}</td>
      <td style="color:var(--muted);font-size:12px">${s.scanned_at}</td>
      <td>
        <button class="action-btn" onclick="deleteScan(${s.id})">Delete</button>
      </td>
    </tr>`;
  }).join('');

  wrap.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Diagnosis</th>
          <th>Confidence</th>
          <th>Patient Name</th>
          <th>Age</th>
          <th>Date & Time</th>
          <th>Action</th>
        </tr>
      </thead>
      <tbody id="table-body">${rows}</tbody>
    </table>`;
}

// ── Filter table by search ──
function filterTable(query) {
  const q    = query.toLowerCase();
  const rows = document.querySelectorAll('#table-body tr');
  rows.forEach(r => {
    r.style.display = r.dataset.disease.includes(q) ? '' : 'none';
  });
}

// ── Delete scan ──
async function deleteScan(id) {
  if (!confirm('Delete this scan from your history?')) return;
  const res = await fetch(`/delete-scan/${id}`, {method:'DELETE'});
  if (res.ok) {
    allScans = allScans.filter(s => s.id !== id);
    if (pieChart)  { pieChart.destroy();  pieChart  = null; }
    if (lineChart) { lineChart.destroy(); lineChart = null; }
    renderCharts(allScans);
    renderTable(allScans);
  } else {
    alert('Could not delete scan. Please try again.');
  }
}

loadDashboard();
</script>
</body>
</html>
"""


# =============================================================================
# ROUTES
# =============================================================================

@dashboard_bp.route('/dashboard')
@login_required
def dashboard():
    return render_template_string(DASHBOARD_HTML)


@dashboard_bp.route('/api/my-stats')
@login_required
def my_stats():
    """Return summary stats for the current user."""
    scans = Diagnosis.query.filter_by(user_id=current_user.id)\
                           .order_by(Diagnosis.scanned_at.desc()).all()

    if not scans:
        return jsonify({
            'user_name'     : current_user.name,
            'total_scans'   : 0,
            'most_common'   : None,
            'avg_confidence': None,
            'last_scan'     : None,
        })

    # Count diseases
    counts = {}
    for s in scans:
        counts[s.disease] = counts.get(s.disease, 0) + 1
    most_common = max(counts, key=counts.get)

    avg_conf  = sum(s.confidence for s in scans) / len(scans)
    last_scan = scans[0].scanned_at.strftime('%d %b %Y')

    return jsonify({
        'user_name'     : current_user.name,
        'total_scans'   : len(scans),
        'most_common'   : most_common,
        'avg_confidence': round(avg_conf, 1),
        'last_scan'     : last_scan,
    })


@dashboard_bp.route('/api/my-history')
@login_required
def my_history():
    """Return all scans for the current user as JSON."""
    scans = Diagnosis.query.filter_by(user_id=current_user.id)\
                           .order_by(Diagnosis.scanned_at.desc()).all()
    return jsonify({'scans': [s.to_dict() for s in scans]})


@dashboard_bp.route('/delete-scan/<int:scan_id>', methods=['DELETE'])
@login_required
def delete_scan(scan_id):
    """Delete a scan — only the owner can delete."""
    scan = Diagnosis.query.get_or_404(scan_id)
    if scan.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    db.session.delete(scan)
    db.session.commit()
    return jsonify({'success': True})