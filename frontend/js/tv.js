/**
 * TV Ekranı SPA Mantığı
 * WebSocket ile gerçek zamanlı güncelleme, ses çalma, otomatik yeniden bağlanma
 */

let tvWs = null;
let reconnectTimer = null;
let lastCalledNumber = null;

// ── Başlangıç ──
document.addEventListener('DOMContentLoaded', () => {
    startClock();
    loadInitialData();
    connectWebSocket();
});

// ── Saat ──
function startClock() {
    function updateClock() {
        const now = new Date();
        document.getElementById('clock').textContent =
            now.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
    }
    updateClock();
    setInterval(updateClock, 1000);
}

// ── İlk Veri ──
async function loadInitialData() {
    try {
        const data = await apiGet('/api/tv/current');
        updateTV(data);
    } catch {}
}

// ── WebSocket ──
function connectWebSocket() {
    try {
        tvWs = createWebSocket('/api/tv/ws');

        tvWs.onopen = () => {
            console.log('TV WebSocket bağlandı');
            if (reconnectTimer) {
                clearTimeout(reconnectTimer);
                reconnectTimer = null;
            }
        };

        tvWs.onmessage = (event) => {
            if (event.data === 'pong') return;
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'PERIOD_CLOSED' || data.period_closed) {
                    window.location.reload();
                    return;
                }
                updateTV(data);

                // Yeni çağrı sesi
                if (data.type === 'CALL' && data.current) {
                    playChime();
                }
            } catch {}
        };


        tvWs.onclose = () => {
            console.log('TV WebSocket kapandı, yeniden bağlanılıyor...');
            reconnectTimer = setTimeout(connectWebSocket, 3000);
        };

        tvWs.onerror = () => {
            tvWs.close();
        };

        // Keep-alive ping
        setInterval(() => {
            if (tvWs && tvWs.readyState === WebSocket.OPEN) {
                tvWs.send('ping');
            }
        }, 25000);

    } catch {
        reconnectTimer = setTimeout(connectWebSocket, 3000);
    }
}

// ── Ekran Güncelle ──
function updateTV(data) {
    const numberEl = document.getElementById('currentNumber');
    const nameEl = document.getElementById('currentName');
    const recentEl = document.getElementById('recentList');

    if (data.tv_enabled === false || (data.settings && data.settings.tv_enabled === false)) {
        lastCalledNumber = null;
        numberEl.textContent = '—';
        nameEl.textContent = 'TV Yayını Durduruldu';
        recentEl.innerHTML = `
            <div class="tv-recent-item">
                <span class="number">⏸</span>
                <span class="text-amber-400 font-medium">TV Ekran Yayını Yönetici Tarafından Geçici Olarak Durduruldu</span>
            </div>
        `;
        return;
    }

    if (data.period_closed) {
        lastCalledNumber = null;
        numberEl.textContent = '—';
        nameEl.textContent = 'Ödeme Sezonu Kapalı';
        recentEl.innerHTML = `
            <div class="tv-recent-item">
                <span class="number">—</span>
                <span class="text-amber-400 font-medium">Aktif Ödeme Sezonu Bulunmamaktadır</span>
            </div>
        `;
        return;
    }

    if (data.current) {
        const newNumber = data.current.queue_number;

        // Yeni numara mı?
        if (newNumber !== lastCalledNumber) {
            lastCalledNumber = newNumber;
            // Animasyonlu geçiş
            numberEl.style.opacity = '0';
            numberEl.style.transform = 'scale(0.5)';
            setTimeout(() => {
                numberEl.textContent = newNumber;
                numberEl.style.opacity = '1';
                numberEl.style.transform = 'scale(1)';
                numberEl.style.transition = 'all 0.5s ease-out';
            }, 200);
        }

        nameEl.textContent = data.current.employee_name || '';
    } else {
        numberEl.textContent = '—';
        nameEl.textContent = '';
    }


    // Son çağrılanlar
    if (data.recent && data.recent.length > 0) {
        recentEl.innerHTML = data.recent.map(item => `
            <div class="tv-recent-item animate-fade-in">
                <span class="number">${item.queue_number}</span>
                <span class="text-white/60">${item.employee_name || ''}</span>
            </div>
        `).join('');
    } else {
        recentEl.innerHTML = `
            <div class="tv-recent-item">
                <span class="number">—</span>
                <span class="text-white/40">Henüz çağrılan yok</span>
            </div>
        `;
    }

}

// ── Ses Çalma ──
function playChime() {
    try {
        const audio = document.getElementById('chimeSound');
        audio.currentTime = 0;
        audio.play().catch(() => {});
    } catch {}

    // Alternatif: Web Audio API ile basit bip sesi
    try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.frequency.value = 880;
        osc.type = 'sine';
        gain.gain.setValueAtTime(0.3, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.5);
        osc.start(ctx.currentTime);
        osc.stop(ctx.currentTime + 0.5);

        // İkinci nota
        setTimeout(() => {
            const osc2 = ctx.createOscillator();
            const gain2 = ctx.createGain();
            osc2.connect(gain2);
            gain2.connect(ctx.destination);
            osc2.frequency.value = 1100;
            osc2.type = 'sine';
            gain2.gain.setValueAtTime(0.3, ctx.currentTime);
            gain2.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.5);
            osc2.start(ctx.currentTime);
            osc2.stop(ctx.currentTime + 0.5);
        }, 200);
    } catch {}
}

// Tam ekran modu (tıklama ile)
document.addEventListener('click', () => {
    if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen().catch(() => {});
    }
});
