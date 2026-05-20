// Utility
function show(el, display = 'block') { if (el) el.style.display = display; }
function hide(el) { if (el) el.style.display = 'none'; }
function setAlert(el, msg, type = 'error') {
  if (!el) return;
  el.className = `alert alert-${type}`;
  el.textContent = msg;
  show(el);
}

// Device fingerprint (simplified)
function getDeviceFingerprint() {
  const nav = window.navigator;
  const raw = [nav.userAgent, nav.language, screen.width, screen.height,
    new Date().getTimezoneOffset(), nav.hardwareConcurrency || ''].join('|');
  let hash = 0;
  for (let i = 0; i < raw.length; i++) {
    hash = ((hash << 5) - hash) + raw.charCodeAt(i);
    hash |= 0;
  }
  return Math.abs(hash).toString(16).padStart(8, '0');
}

// ── Register ─────────────────────────────────────────────────────────────────
if (document.getElementById('registerForm')) {
  document.getElementById('registerForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const alert = document.getElementById('formAlert');
    const btn = document.getElementById('submitBtn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span>';

    const body = {
      username: document.getElementById('username').value,
      email: document.getElementById('email').value,
      password: document.getElementById('password').value
    };
    const confirmPw = document.getElementById('confirmPassword').value;
    if (body.password !== confirmPw) {
      setAlert(alert, 'Passwords do not match');
      btn.disabled = false; btn.textContent = 'Create Account';
      return;
    }

    try {
      const res = await fetch('/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await res.json();
      if (data.success) {
        setAlert(alert, 'Account created! Redirecting to login...', 'success');
        setTimeout(() => window.location = '/login', 1500);
      } else {
        setAlert(alert, data.error || 'Registration failed');
      }
    } catch (err) {
      setAlert(alert, 'Network error. Try again.');
    }
    btn.disabled = false; btn.textContent = 'Create Account';
  });
}

// ── Login ─────────────────────────────────────────────────────────────────────
if (document.getElementById('loginForm')) {
  document.getElementById('loginForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const alert = document.getElementById('formAlert');
    const btn = document.getElementById('submitBtn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Analyzing...';

    const body = {
      username: document.getElementById('username').value,
      password: document.getElementById('password').value,
      device_fingerprint: getDeviceFingerprint()
    };

    try {
      const res = await fetch('/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await res.json();

      if (data.success) {
        const level = data.risk_level;
        if (level === 'medium') {
          setAlert(alert, `⚠️ Suspicious activity detected (risk score: ${data.risk_score}). Proceed with caution.`, 'warning');
          setTimeout(() => window.location = data.redirect, 2000);
        } else {
          window.location = data.redirect;
        }
      } else {
        let msg = data.error || 'Login failed';
        if (data.risk_score) msg += ` (Risk: ${data.risk_score})`;
        setAlert(alert, msg);
      }
    } catch (err) {
      setAlert(alert, 'Network error. Try again.');
    }
    btn.disabled = false; btn.textContent = 'Sign In';
  });
}

// ── Dashboard ─────────────────────────────────────────────────────────────────
if (document.getElementById('dashboardMain')) {
  loadDashboard();
}

async function loadDashboard() {
  const res = await fetch('/api/dashboard');
  if (!res.ok) { window.location = '/login'; return; }
  const data = await res.json();

  // Last login info
  if (data.last_login) {
    document.getElementById('lastLoginTime').textContent = new Date(data.last_login.created_at + 'Z').toLocaleString();
    document.getElementById('lastLoginIP').textContent = data.last_login.ip_address;
    const score = data.last_login.risk_score;
    document.getElementById('lastRiskScore').textContent = score;
    drawGauge(score);
    const badge = document.getElementById('riskBadge');
    badge.textContent = score < 30 ? 'LOW RISK' : score < 60 ? 'MEDIUM RISK' : 'HIGH RISK';
    badge.className = 'risk-badge ' + (score < 30 ? 'risk-low' : score < 60 ? 'risk-medium' : 'risk-high');
  }

  // Devices
  const devList = document.getElementById('deviceList');
  if (devList) {
    devList.innerHTML = data.devices.map(d => `
      <tr>
        <td>${d.fingerprint}</td>
        <td style="max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${d.user_agent}</td>
        <td>${new Date(d.first_seen + 'Z').toLocaleDateString()}</td>
        <td>${new Date(d.last_seen + 'Z').toLocaleDateString()}</td>
      </tr>`).join('');
  }

  // Attempts table
  const tbody = document.getElementById('attemptsTable');
  if (tbody) {
    tbody.innerHTML = data.attempts.map(a => `
      <tr>
        <td>${new Date(a.created_at + 'Z').toLocaleString()}</td>
        <td>${a.ip_address}</td>
        <td><span class="${getRiskClass(a.risk_score)}" style="padding:.2rem .5rem;border-radius:4px;font-size:.8rem;">${a.risk_score}</span></td>
        <td>${a.success ? '<span class="badge badge-success">✓ Success</span>' : '<span class="badge badge-fail">✗ Failed</span>'}</td>
      </tr>`).join('');
  }

  // Risk history chart
  if (data.risk_history.length > 0) {
    const labels = data.risk_history.map((_, i) => `Login -${i}`).reverse();
    const scores = data.risk_history.map(r => r.risk_score).reverse();
    const ctx = document.getElementById('riskChart');
    if (ctx) {
      new Chart(ctx, {
        type: 'line',
        data: {
          labels,
          datasets: [{
            label: 'Risk Score',
            data: scores,
            borderColor: '#6366f1',
            backgroundColor: 'rgba(99,102,241,.15)',
            fill: true,
            tension: 0.4,
            pointBackgroundColor: scores.map(s => s < 30 ? '#10b981' : s < 60 ? '#f59e0b' : '#ef4444')
          }]
        },
        options: {
          responsive: true,
          plugins: { legend: { labels: { color: '#94a3b8' } } },
          scales: {
            x: { ticks: { color: '#94a3b8' }, grid: { color: '#1e293b' } },
            y: { min: 0, max: 100, ticks: { color: '#94a3b8' }, grid: { color: '#1e293b' } }
          }
        }
      });
    }
  }
}

function getRiskClass(score) {
  return score < 30 ? 'risk-low risk-badge' : score < 60 ? 'risk-medium risk-badge' : 'risk-high risk-badge';
}

function drawGauge(score) {
  const canvas = document.getElementById('gaugeCanvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  canvas.width = 200; canvas.height = 110;

  const cx = 100, cy = 100, r = 80;
  const startAngle = Math.PI, endAngle = 2 * Math.PI;
  const scoreAngle = startAngle + (score / 100) * Math.PI;

  // Background arc
  ctx.beginPath();
  ctx.arc(cx, cy, r, startAngle, endAngle);
  ctx.strokeStyle = '#1e293b';
  ctx.lineWidth = 18;
  ctx.stroke();

  // Color gradient based on score
  const color = score < 30 ? '#10b981' : score < 60 ? '#f59e0b' : '#ef4444';
  ctx.beginPath();
  ctx.arc(cx, cy, r, startAngle, scoreAngle);
  ctx.strokeStyle = color;
  ctx.lineWidth = 18;
  ctx.lineCap = 'round';
  ctx.stroke();
}

// ── Admin Dashboard ───────────────────────────────────────────────────────────
if (document.getElementById('adminMain')) {
  loadAdmin();
}

async function loadAdmin() {
  const res = await fetch('/api/admin');
  if (!res.ok) { window.location = '/login'; return; }
  const data = await res.json();

  // Failed logins chart
  const failCtx = document.getElementById('failedChart');
  if (failCtx && data.failed_by_day.length > 0) {
    new Chart(failCtx, {
      type: 'bar',
      data: {
        labels: data.failed_by_day.map(r => r.day),
        datasets: [{
          label: 'Failed Logins',
          data: data.failed_by_day.map(r => r.count),
          backgroundColor: 'rgba(239,68,68,.6)',
          borderColor: '#ef4444',
          borderWidth: 1,
          borderRadius: 4
        }]
      },
      options: {
        responsive: true,
        plugins: { legend: { labels: { color: '#94a3b8' } } },
        scales: {
          x: { ticks: { color: '#94a3b8' }, grid: { color: '#1e293b' } },
          y: { ticks: { color: '#94a3b8' }, grid: { color: '#1e293b' } }
        }
      }
    });
  }

  // Risk distribution pie
  const riskCtx = document.getElementById('riskDistChart');
  if (riskCtx && data.risk_dist.length > 0) {
    const colorMap = { low: '#10b981', medium: '#f59e0b', high: '#ef4444' };
    new Chart(riskCtx, {
      type: 'doughnut',
      data: {
        labels: data.risk_dist.map(r => r.risk_level.toUpperCase()),
        datasets: [{
          data: data.risk_dist.map(r => r.count),
          backgroundColor: data.risk_dist.map(r => colorMap[r.risk_level] || '#6366f1'),
          borderWidth: 0
        }]
      },
      options: {
        responsive: true,
        plugins: {
          legend: { position: 'bottom', labels: { color: '#94a3b8', padding: 15 } }
        }
      }
    });
  }

  // Risky users table
  const riskyTbody = document.getElementById('riskyUsersTable');
  if (riskyTbody) {
    riskyTbody.innerHTML = data.risky_users.map(u => `
      <tr>
        <td>${u.username}</td>
        <td><span class="${getRiskClass(u.avg_risk)}">${u.avg_risk.toFixed(1)}</span></td>
        <td>${u.attempts}</td>
        <td>${u.failures}</td>
      </tr>`).join('');
  }

  // Users table
  const usersTbody = document.getElementById('usersTable');
  if (usersTbody) {
    usersTbody.innerHTML = data.users.map(u => `
      <tr>
        <td>${u.id}</td>
        <td>${u.username}</td>
        <td>${u.email}</td>
        <td>${u.is_locked
          ? `<span class="badge badge-fail">Locked</span> <button class="btn btn-success" style="padding:.2rem .6rem;font-size:.75rem;" onclick="unlockUser(${u.id})">Unlock</button>`
          : '<span class="badge badge-success">Active</span>'}</td>
        <td>${u.failed_attempts}</td>
        <td>${u.last_login || 'Never'}</td>
      </tr>`).join('');
  }
}

async function unlockUser(id) {
  await fetch(`/api/admin/unlock/${id}`, { method: 'POST' });
  loadAdmin();
}