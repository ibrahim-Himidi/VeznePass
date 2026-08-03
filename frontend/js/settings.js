/**
 * Settings & Analytics Front-End Controller
 */

let currentSettings = {
    tv_enabled: true,
    queue_enabled: true,
    face_rec_mode: 'SIMULATION'
};

let activeTab = 'paid';
let paidData = [];
let unpaidData = [];

document.addEventListener('DOMContentLoaded', async () => {
    await initSettings();
    await loadAnalytics();
    await loadPaidList();
    await loadUnpaidList();
});

async function initSettings() {
    try {
        currentSettings = await apiGet('/api/settings');
        updateSettingsUI();
    } catch (err) {
        showToast('Ayarlar yüklenemedi: ' + err.message, 'error');
    }
}

function updateSettingsUI() {
    // TV Toggle
    const tvToggle = document.getElementById('tvToggle');
    const tvBadge = document.getElementById('tvStatusBadge');
    if (tvToggle && tvBadge) {
        tvToggle.checked = currentSettings.tv_enabled;
        if (currentSettings.tv_enabled) {
            tvBadge.textContent = 'YAYINDA';
            tvBadge.className = 'text-xs px-2.5 py-1 rounded-full font-bold bg-green-100 text-green-700';
        } else {
            tvBadge.textContent = 'KAPALI';
            tvBadge.className = 'text-xs px-2.5 py-1 rounded-full font-bold bg-red-100 text-red-700';
        }
    }

    // Queue Toggle
    const queueToggle = document.getElementById('queueToggle');
    const queueBadge = document.getElementById('queueStatusBadge');
    if (queueToggle && queueBadge) {
        queueToggle.checked = currentSettings.queue_enabled;
        if (currentSettings.queue_enabled) {
            queueBadge.textContent = 'AKTİF';
            queueBadge.className = 'text-xs px-2.5 py-1 rounded-full font-bold bg-green-100 text-green-700';
        } else {
            queueBadge.textContent = 'DURDURULDU';
            queueBadge.className = 'text-xs px-2.5 py-1 rounded-full font-bold bg-amber-100 text-amber-700';
        }
    }

    // Face Rec Select
    const faceSelect = document.getElementById('faceRecModeSelect');
    if (faceSelect) {
        faceSelect.value = currentSettings.face_rec_mode || 'SIMULATION';
    }
}

async function toggleTV(enabled) {
    try {
        const res = await apiPost('/api/settings', { tv_enabled: enabled });
        currentSettings = res.settings;
        updateSettingsUI();
        showToast(enabled ? 'TV Ekran Yayını Açıldı' : 'TV Ekran Yayını Kapatıldı', enabled ? 'success' : 'warning');
    } catch (err) {
        showToast('TV ayarı güncellenemedi: ' + err.message, 'error');
    }
}

async function toggleQueue(enabled) {
    try {
        const res = await apiPost('/api/settings', { queue_enabled: enabled });
        currentSettings = res.settings;
        updateSettingsUI();
        showToast(enabled ? 'Sıra Alma Sistemi Açıldı' : 'Sıra Alma Sistemi Durduruldu', enabled ? 'success' : 'warning');
    } catch (err) {
        showToast('Sıra ayarı güncellenemedi: ' + err.message, 'error');
    }
}

async function changeFaceRecMode(mode) {
    try {
        const res = await apiPost('/api/settings', { face_rec_mode: mode });
        currentSettings = res.settings;
        updateSettingsUI();
        showToast('Yüz tanıma modu güncellendi: ' + mode, 'success');
    } catch (err) {
        showToast('Yüz tanıma modu değiştirilemedi: ' + err.message, 'error');
    }
}

async function loadAnalytics() {
    try {
        const data = await apiGet('/api/settings/analytics');
        
        document.getElementById('statTotalBudget').textContent = '₺' + data.total_budget.toLocaleString('tr-TR', {minimumFractionDigits:2});
        document.getElementById('statPaidSum').textContent = '₺' + data.paid_sum.toLocaleString('tr-TR', {minimumFractionDigits:2});
        document.getElementById('statUnpaidSum').textContent = '₺' + data.unpaid_sum.toLocaleString('tr-TR', {minimumFractionDigits:2});
        
        document.getElementById('statTotalEmp').textContent = data.total_employees;
        document.getElementById('statPaidEmp').textContent = data.paid_employees;
        document.getElementById('statUnpaidEmp').textContent = data.unpaid_employees;

        document.getElementById('statCompletionPct').textContent = '%' + data.completion_percentage;
        document.getElementById('statProgressBar').style.width = data.completion_percentage + '%';

        document.getElementById('statAvgWait').textContent = data.avg_wait_minutes + ' dk';
        document.getElementById('statAvgProc').textContent = data.avg_process_minutes + ' dk';

        // Hourly Chart
        renderHourlyChart(data.hourly_stats);
    } catch (err) {
        console.error('Analiz yüklenemedi:', err);
    }
}

function renderHourlyChart(hourlyStats) {
    const container = document.getElementById('hourlyChartContainer');
    if (!container) return;

    if (!hourlyStats || hourlyStats.length === 0) {
        container.innerHTML = `<p class="text-xs text-slate-400 text-center py-6">Henüz bugün tamamlanmış ödeme kaydı bulunmuyor.</p>`;
        return;
    }

    const maxCount = Math.max(...hourlyStats.map(h => h.count), 1);

    let html = `<div class="space-y-2">`;
    for (const h of hourlyStats) {
        const pct = Math.round((h.count / maxCount) * 100);
        html += `
            <div class="flex items-center gap-3 text-xs">
                <span class="w-14 font-mono font-bold text-slate-600">${h.hour}</span>
                <div class="flex-1 bg-slate-200 h-5 rounded-md overflow-hidden flex items-center">
                    <div class="bg-blue-600 h-5 rounded-md transition-all duration-500" style="width: ${pct}%"></div>
                </div>
                <span class="w-20 font-semibold text-slate-800 text-right">${h.count} kişi</span>
                <span class="w-28 font-mono text-green-700 text-right">₺${h.sum.toLocaleString('tr-TR', {minimumFractionDigits:2})}</span>
            </div>
        `;
    }
    html += `</div>`;
    container.innerHTML = html;
}

async function loadPaidList(q = '') {
    try {
        const res = await apiGet(`/api/settings/paid-list?q=${encodeURIComponent(q)}`);
        paidData = res.items;
        document.getElementById('paidTabCount').textContent = res.total_count;
        renderPaidTable(paidData);
    } catch (err) {
        console.error('Ödenenler listesi hatası:', err);
    }
}

function renderPaidTable(items) {
    const tbody = document.getElementById('paidTableBody');
    if (!tbody) return;

    if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center py-8 text-slate-400">Ödenmiş kayıt bulunamadı.</td></tr>`;
        return;
    }

    tbody.innerHTML = items.map(item => `
        <tr class="hover:bg-slate-50 transition">
            <td class="p-3 font-mono font-bold text-blue-700">${item.queue_number}</td>
            <td class="p-3 font-bold text-slate-800">${item.full_name}</td>
            <td class="p-3 font-mono">${item.tc_last4}</td>
            <td class="p-3">Sayfa ${item.page_no} / Satır ${item.line_no}</td>
            <td class="p-3 font-mono font-bold text-green-600">₺${item.amount.toLocaleString('tr-TR', {minimumFractionDigits:2})}</td>
            <td class="p-3 font-mono text-slate-400">${item.completed_at ? item.completed_at.substring(11, 19) : '-'}</td>
        </tr>
    `).join('');
}

async function loadUnpaidList(q = '') {
    try {
        const res = await apiGet(`/api/settings/unpaid-list?q=${encodeURIComponent(q)}`);
        unpaidData = res.items;
        document.getElementById('unpaidTabCount').textContent = res.total_count;
        renderUnpaidTable(unpaidData);
    } catch (err) {
        console.error('Ödenmeyenler listesi hatası:', err);
    }
}

function renderUnpaidTable(items) {
    const tbody = document.getElementById('unpaidTableBody');
    if (!tbody) return;

    if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center py-8 text-slate-400">Tüm çalışanlara ödeme yapılmış!</td></tr>`;
        return;
    }

    tbody.innerHTML = items.map(item => {
        let badgeClass = 'bg-slate-100 text-slate-600';
        if (item.has_queue) badgeClass = 'bg-blue-100 text-blue-700 font-bold';

        return `
            <tr class="hover:bg-slate-50 transition">
                <td class="p-3"><span class="px-2 py-0.5 rounded-full text-xs ${badgeClass}">${item.status}</span></td>
                <td class="p-3 font-bold text-slate-800">${item.full_name}</td>
                <td class="p-3 font-mono">${item.tc_last4}</td>
                <td class="p-3">Sayfa ${item.page_no} / Satır ${item.line_no}</td>
                <td class="p-3 font-mono font-bold text-amber-600">₺${item.amount.toLocaleString('tr-TR', {minimumFractionDigits:2})}</td>
                <td class="p-3 font-mono text-slate-500">${item.queue_number || '-'}</td>
            </tr>
        `;
    }).join('');
}

function switchSettingsTab(tab) {
    activeTab = tab;

    const btnPaid = document.getElementById('tabPaidBtn');
    const btnUnpaid = document.getElementById('tabUnpaidBtn');
    const btnAnalytics = document.getElementById('tabAnalyticsBtn');

    const panelPaid = document.getElementById('panelPaid');
    const panelUnpaid = document.getElementById('panelUnpaid');
    const panelAnalytics = document.getElementById('panelAnalytics');

    const searchBox = document.getElementById('searchContainer');

    // Reset styles
    [btnPaid, btnUnpaid, btnAnalytics].forEach(b => {
        if (b) {
            b.className = 'px-4 py-2 rounded-xl font-semibold text-sm transition bg-slate-100 text-slate-600 hover:bg-slate-200 flex items-center gap-2';
        }
    });

    [panelPaid, panelUnpaid, panelAnalytics].forEach(p => p && p.classList.add('hidden'));

    if (tab === 'paid') {
        btnPaid.className = 'px-4 py-2 rounded-xl font-semibold text-sm transition bg-blue-600 text-white shadow-sm flex items-center gap-2';
        panelPaid.classList.remove('hidden');
        if (searchBox) searchBox.classList.remove('hidden');
    } else if (tab === 'unpaid') {
        btnUnpaid.className = 'px-4 py-2 rounded-xl font-semibold text-sm transition bg-amber-600 text-white shadow-sm flex items-center gap-2';
        panelUnpaid.classList.remove('hidden');
        if (searchBox) searchBox.classList.remove('hidden');
    } else if (tab === 'analytics') {
        btnAnalytics.className = 'px-4 py-2 rounded-xl font-semibold text-sm transition bg-purple-600 text-white shadow-sm flex items-center gap-2';
        panelAnalytics.classList.remove('hidden');
        if (searchBox) searchBox.classList.add('hidden');
    }
}

function onTabSearch(q) {
    if (activeTab === 'paid') {
        loadPaidList(q);
    } else if (activeTab === 'unpaid') {
        loadUnpaidList(q);
    }
}

// Face Modal Simulator
function openFaceTestModal() {
    const modal = document.getElementById('faceTestModal');
    if (modal) modal.classList.remove('hidden');

    const statusEl = document.getElementById('faceScanStatus');
    if (statusEl) {
        statusEl.innerHTML = `<span class="w-2 h-2 rounded-full bg-purple-400 animate-ping"></span> Yüz Nirengi Noktaları taranıyor...`;
    }

    setTimeout(() => {
        if (statusEl) {
            statusEl.innerHTML = `✅ Kimlik Doğrulandı (%99.4 Uyum)`;
            statusEl.className = `absolute bottom-3 bg-green-900/80 backdrop-blur-md px-3 py-1 rounded-full text-xs font-semibold text-green-200 flex items-center gap-1.5`;
        }
    }, 1500);
}

function closeFaceTestModal() {
    const modal = document.getElementById('faceTestModal');
    if (modal) modal.classList.add('hidden');
}
