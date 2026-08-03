/**
 * Ortak API katmanı — Fetch wrapper ve WebSocket yardımcıları
 */
const API_BASE = '';

async function apiGet(url) {
    const res = await fetch(API_BASE + url);
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Sunucu hatası' }));
        throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return res.json();
}

async function apiPost(url, data = null) {
    const opts = { method: 'POST', headers: {} };
    if (data) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(data);
    }
    const res = await fetch(API_BASE + url, opts);
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Sunucu hatası' }));
        throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return res.json();
}

async function apiUpload(url, formData) {
    const res = await fetch(API_BASE + url, { method: 'POST', body: formData });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Sunucu hatası' }));
        throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return res.json();
}

function createWebSocket(path) {
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    return new WebSocket(`${proto}//${location.host}${path}`);
}

function showToast(message, type = 'info', duration = 3000) {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transition = 'opacity 0.3s';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

function formatWaitTime(seconds) {
    if (seconds < 60) return `${seconds} ${typeof t === 'function' ? t('seconds') : 'saniye'}`;
    const min = Math.ceil(seconds / 60);
    return `~${min} ${typeof t === 'function' ? t('minutes') : 'dakika'}`;
}
