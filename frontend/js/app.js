/**
 * Çalışan SPA Mantığı
 * Form submit, polling/WebSocket kademeli yükseltme, durum yönetimi
 */

// ── Durum ──
let ticketId = null;
let queueData = null;
let pollingInterval = null;
let ws = null;
let wsMode = false;

// ── Başlangıç ──
document.addEventListener('DOMContentLoaded', () => {
    initLanguage();
    checkActivePeriodOnStart();

    // Form submit
    document.getElementById('takeNumberForm').addEventListener('submit', handleFormSubmit);
});

async function checkActivePeriodOnStart() {
    const savedTicket = localStorage.getItem('queue_ticket_id');
    if (savedTicket) {
        ticketId = parseInt(savedTicket);
        await checkExistingTicket();
    } else {
        try {
            const current = await apiGet('/api/queue/current');
            if (current.period_closed) {
                showNoPeriodView();
            } else {
                hideNoPeriodView();
            }
        } catch {
            hideNoPeriodView();
        }
    }
}


// Dil değiştiğinde dinamik içeriği güncelle
function onLanguageChange(lang) {
    if (queueData) updateDisplay(queueData);
}

// ── Form Submit ──
async function handleFormSubmit(e) {
    e.preventDefault();
    const btn = document.getElementById('submitBtn');
    const errorDiv = document.getElementById('formError');
    errorDiv.classList.add('hidden');

    const fullName = document.getElementById('fullName').value.trim();
    const tcLast4 = document.getElementById('tcLast4').value.trim();

    if (!fullName || !tcLast4 || tcLast4.length !== 4) {
        errorDiv.textContent = t('errorGeneral');
        errorDiv.classList.remove('hidden');
        return;
    }

    btn.disabled = true;
    btn.querySelector('span').textContent = t('btnLoading');

    try {
        const data = await apiPost('/api/queue/take-number', { full_name: fullName, tc_last4: tcLast4 });
        ticketId = data.ticket_id;
        localStorage.setItem('queue_ticket_id', ticketId);
        queueData = data;
        showTrackView(data);
    } catch (err) {
        errorDiv.textContent = err.message || t('errorGeneral');
        errorDiv.classList.remove('hidden');
    } finally {
        btn.disabled = false;
        btn.querySelector('span').textContent = t('btnTakeNumber');
    }
}

// ── Mevcut Sırayı Kontrol ──
async function checkExistingTicket() {
    try {
        const data = await apiGet(`/api/queue/status?ticket_id=${ticketId}`);
        queueData = data;
        
        if (data.period_closed) {
            showNoPeriodView();
            return;
        }

        hideNoPeriodView();

        if (data.status === 'COMPLETED') {
            showCompletedOverlay();
        } else if (data.status === 'SKIPPED') {
            showTrackView(data);
        } else {
            showTrackView(data);
        }
    } catch {
        // Sıra bulunamadı veya dönem kapalı, kontrol et
        try {
            const current = await apiGet('/api/queue/current');
            if (current.period_closed) {
                showNoPeriodView();
            } else {
                hideNoPeriodView();
                localStorage.removeItem('queue_ticket_id');
                ticketId = null;
            }
        } catch {
            hideNoPeriodView();
            localStorage.removeItem('queue_ticket_id');
            ticketId = null;
        }
    }
}

function showNoPeriodView() {
    stopTracking();
    hideOverlays();
    localStorage.removeItem('queue_ticket_id');
    ticketId = null;
    queueData = null;
    document.getElementById('formSection').classList.add('hidden');
    document.getElementById('trackSection').classList.add('hidden');
    document.getElementById('noPeriodSection').classList.remove('hidden');
}

function hideNoPeriodView() {
    document.getElementById('noPeriodSection').classList.add('hidden');
    document.getElementById('formSection').classList.remove('hidden');
}


// ── Takip Görünümüne Geç ──
function showTrackView(data) {
    document.getElementById('formSection').classList.add('hidden');
    document.getElementById('trackSection').classList.remove('hidden');
    document.getElementById('trackSection').classList.add('animate-slide-up');
    updateDisplay(data);
    startTracking(data.ahead_count);
}

// ── Ekranı Güncelle ──
function updateDisplay(data) {
    document.getElementById('queueNumberDisplay').textContent = data.queue_number || '—';
    document.getElementById('currentServingDisplay').textContent = data.current_serving || t('noOneServing');
    document.getElementById('aheadCountDisplay').textContent = data.ahead_count ?? 0;
    document.getElementById('estimatedWaitDisplay').textContent = formatWaitTime(data.estimated_wait || 0);

    // Durum rozeti
    const badgeDiv = document.getElementById('statusBadge');
    if (data.status === 'CALLED') {
        showCalledOverlay(data.queue_number);
    } else if (data.status === 'COMPLETED') {
        showCompletedOverlay();
    } else if (data.status === 'SKIPPED') {
        badgeDiv.innerHTML = `<span class="badge badge-skipped">${t('statusSkipped')}</span>`;
    } else {
        badgeDiv.innerHTML = `<span class="badge badge-waiting">⏳ ${t('statusWaiting')}</span>`;
        hideOverlays();
    }
}

// ── ÇAĞRILDI Overlay ──
function showCalledOverlay(number) {
    const overlay = document.getElementById('calledOverlay');
    document.getElementById('calledNumber').textContent = number || '—';
    overlay.classList.remove('hidden');
    overlay.classList.add('animate-shake');

    // Titreşim
    if (navigator.vibrate) {
        navigator.vibrate([200, 100, 200, 100, 200]);
    }
}

// ── ÖDENDİ Overlay ──
function showCompletedOverlay() {
    document.getElementById('calledOverlay').classList.add('hidden');
    const el = document.getElementById('completedOverlay');
    el.classList.remove('hidden');
    el.classList.add('flex');
    stopTracking();
    setTimeout(() => {
        localStorage.removeItem('queue_ticket_id');
    }, 5000);
}

function hideOverlays() {
    document.getElementById('calledOverlay').classList.add('hidden');
    const el = document.getElementById('completedOverlay');
    el.classList.add('hidden');
    el.classList.remove('flex');
}

// ── Kademeli Yükseltme: Polling ↔ WebSocket ──
function startTracking(aheadCount) {
    if (aheadCount > 10) {
        startPolling();
    } else {
        startWebSocket();
    }
}

// Polling
function startPolling() {
    stopTracking();
    wsMode = false;
    updateConnectionStatus('polling');

    const poll = async () => {
        try {
            const data = await apiGet(`/api/queue/status?ticket_id=${ticketId}`);
            queueData = data;
            updateDisplay(data);

            // Önündeki <=10 olunca WebSocket'e geç
            if (data.ahead_count <= 10 && data.status === 'WAITING') {
                startWebSocket();
            }
        } catch {
            updateConnectionStatus('error');
        }
    };

    poll(); // İlk çağrı hemen
    pollingInterval = setInterval(poll, 30000); // 30sn
}

// WebSocket
function startWebSocket() {
    stopTracking();
    wsMode = true;

    try {
        ws = createWebSocket(`/api/queue/ws/${ticketId}`);

        ws.onopen = () => {
            updateConnectionStatus('live');
        };

        ws.onmessage = (event) => {
            if (event.data === 'pong') return;
            try {
                const data = JSON.parse(event.data);
                if (data.period_closed || data.type === 'PERIOD_CLOSED') {
                    showNoPeriodView();
                    return;
                }

                queueData = data;
                updateDisplay(data);

                // Eğer > 10 olursa polling'e geri dön
                if (data.ahead_count > 10 && data.status === 'WAITING') {
                    startPolling();
                }
            } catch {}
        };


        ws.onclose = () => {
            updateConnectionStatus('error');
            // 5 saniye sonra yeniden bağlan
            setTimeout(() => {
                if (ticketId && !pollingInterval) {
                    startWebSocket();
                }
            }, 5000);
        };

        ws.onerror = () => {
            updateConnectionStatus('error');
        };

        // Ping/pong keep-alive
        setInterval(() => {
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send('ping');
            }
        }, 25000);

    } catch {
        // WebSocket desteklenmiyorsa polling'e düş
        startPolling();
    }
}

function stopTracking() {
    if (pollingInterval) {
        clearInterval(pollingInterval);
        pollingInterval = null;
    }
    if (ws) {
        ws.close();
        ws = null;
    }
}

function updateConnectionStatus(status) {
    const dot = document.getElementById('connDot');
    const text = document.getElementById('connText');

    switch (status) {
        case 'polling':
            dot.className = 'w-2 h-2 rounded-full bg-yellow-400';
            text.textContent = t('connectionPolling');
            break;
        case 'live':
            dot.className = 'w-2 h-2 rounded-full bg-green-400 animate-pulse';
            text.textContent = t('connectionLive');
            break;
        case 'error':
            dot.className = 'w-2 h-2 rounded-full bg-red-400';
            text.textContent = t('connectionError');
            break;
    }
}

// ── Çıkış ──
async function leaveQueue() {
    const confirmMsg = (typeof t === 'function' ? t('confirmLeaveQueue') : null) || 'Sıradan çıkmak istediğinize emin misiniz? Sıranız iptal edilecektir.';
    if (!confirm(confirmMsg)) {
        return;
    }

    if (ticketId) {
        try {
            await apiPost(`/api/queue/cancel?ticket_id=${ticketId}`);
        } catch (err) {
            console.error('Sıra iptal edilirken sunucu hatası:', err);
        }
    }

    stopTracking();
    localStorage.removeItem('queue_ticket_id');
    ticketId = null;
    queueData = null;
    hideOverlays();
    document.getElementById('trackSection').classList.add('hidden');
    document.getElementById('formSection').classList.remove('hidden');
    document.getElementById('takeNumberForm').reset();
}
