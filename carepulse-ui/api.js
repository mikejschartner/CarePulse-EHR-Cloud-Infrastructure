'use strict';
/** CarePulse API client — talks to the local FastAPI backend through Nginx. */
const CarePulseAPI = (() => {
  const TOKEN_KEY = 'carepulse-token';
  const base = '';

  function token() {
    try { return sessionStorage.getItem(TOKEN_KEY); } catch { return null; }
  }
  function setToken(t) {
    try {
      if (t) sessionStorage.setItem(TOKEN_KEY, t);
      else sessionStorage.removeItem(TOKEN_KEY);
    } catch { /* ignore */ }
  }

  async function request(path, opts = {}) {
    const headers = Object.assign({ 'Content-Type': 'application/json' }, opts.headers || {});
    const t = token();
    if (t) headers.Authorization = `Bearer ${t}`;
    const res = await fetch(base + path, Object.assign({}, opts, { headers, credentials: 'same-origin' }));
    let body = null;
    const text = await res.text();
    try { body = text ? JSON.parse(text) : null; } catch { body = text; }
    if (!res.ok) {
      const detail = (body && body.detail) || res.statusText || 'Request failed';
      const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
      err.status = res.status;
      err.body = body;
      throw err;
    }
    return body;
  }

  return {
    token,
    setToken,
    login: (email, password) => request('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
    logout: () => request('/api/auth/logout', { method: 'POST' }),
    me: () => request('/api/auth/me'),
    patients: () => request('/api/patients'),
    createPatient: (data) => request('/api/patients', { method: 'POST', body: JSON.stringify(data) }),
    records: () => request('/api/records'),
    myRecords: () => request('/api/me/records'),
    saveRecord: (data) => request('/api/records', { method: 'POST', body: JSON.stringify(data) }),
    appointments: () => request('/api/appointments'),
    myAppointments: () => request('/api/me/appointments'),
    createAppointment: (data) => request('/api/appointments', { method: 'POST', body: JSON.stringify(data) }),
    updateAppointment: (id, status) => request(`/api/appointments/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    messages: () => request('/api/messages'),
    sendMessage: (text, thread_id) => request('/api/messages', { method: 'POST', body: JSON.stringify({ text, thread_id: thread_id ?? null }) }),
    markRead: () => request('/api/messages/mark-read', { method: 'POST' }),
    billing: () => request('/api/billing'),
    getSettings: () => request('/api/settings'),
    putSettings: (data) => request('/api/settings', { method: 'PUT', body: JSON.stringify(data) }),
    resetDemo: () => request('/api/settings/reset-demo', { method: 'POST' }),
    audit: () => request('/api/security/audit'),
    labSettings: () => request('/api/lab/settings'),
    putLabSettings: (data) => request('/api/lab/settings', { method: 'PUT', body: JSON.stringify(data) }),
    restoreLab: () => request('/api/lab/settings/restore', { method: 'POST' }),
    startTest: (data) => request('/api/tests', { method: 'POST', body: JSON.stringify(data) }),
    stopTest: (id) => request(`/api/tests/${id}/stop`, { method: 'POST' }),
    patchTraffic: (id, rate) => request(`/api/tests/${id}/traffic`, { method: 'PATCH', body: JSON.stringify({ rate }) }),
    listTests: () => request('/api/tests'),
    getTest: (id) => request(`/api/tests/${id}`),
    exportTestUrl: (id) => `/api/tests/${id}/export`,
    metrics: () => request('/api/metrics'),
    logs: () => request('/api/logs'),
    scale: (data) => request('/api/scaling', { method: 'POST', body: JSON.stringify(data) }),
    fault: (fault) => request('/api/faults', { method: 'POST', body: JSON.stringify({ fault }) }),
    recover: () => request('/api/recovery', { method: 'POST' }),
    health: () => request('/api/health'),
  };
})();
