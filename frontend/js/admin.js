/**
 * Admin SPA Mantığı
 * Excel yükleme, sıra yönetimi, canlı arama, liste güncelleme
 */

let currentQueueId = null;
let refreshTimer = null;
let searchDebounce = null;

// ── Başlangıç ──
document.addEventListener('DOMContentLoaded', () => {
    setupUploadZone();
    setupSearch();
    checkActiveSession();
});

// ── Aktif dönem kontrolü ──
async function checkActiveSession() {
    try {
        const stats = await apiGet('/api/admin/stats');
        if (stats.total_employees > 0) {
            showMainSection();
            updateStats(stats);
            loadQueueList();
            loadNoQueueList();
            startAutoRefresh();
        } else {
            showUploadSection();
        }
    } catch {
        showUploadSection();
    }
}


// ── Excel Sürükle-Bırak ──
function setupUploadZone() {
    const zone = document.getElementById('uploadZone');
    const input = document.getElementById('fileInput');

    zone.addEventListener('click', () => input.click());

    zone.addEventListener('dragover', (e) => {
        e.preventDefault();
        zone.classList.add('dragover');
    });

    zone.addEventListener('dragleave', () => {
        zone.classList.remove('dragover');
    });

    zone.addEventListener('drop', (e) => {
        e.preventDefault();
        zone.classList.remove('dragover');
        const file = e.dataTransfer.files[0];
        if (file) uploadFile(file);
    });

    input.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) uploadFile(file);
    });
}

async function uploadFile(file) {
    const status = document.getElementById('uploadStatus');
    status.className = 'mt-4 p-3 rounded-xl text-sm text-center bg-blue-50 text-blue-700';
    status.textContent = 'Yükleniyor...';
    status.classList.remove('hidden');

    const rowsPerPage = document.getElementById('rowsPerPageInput')?.value || 25;

    try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('period_name', `Maaş Dönemi - ${new Date().toLocaleDateString('tr-TR')}`);
        formData.append('rows_per_page', rowsPerPage);

        const result = await apiUpload('/api/admin/upload-excel', formData);
        status.className = 'mt-4 p-3 rounded-xl text-sm text-center bg-green-50 text-green-700';
        status.textContent = `✅ ${result.message}`;

        setTimeout(() => {
            showMainSection();
            checkActiveSession();
        }, 1500);
    } catch (err) {
        status.className = 'mt-4 p-3 rounded-xl text-sm text-center bg-red-50 text-red-700';
        status.textContent = `❌ ${err.message}`;
    }
}




function showMainSection() {
    document.getElementById('uploadSection').classList.add('hidden');
    document.getElementById('mainSection').classList.remove('hidden');
    document.getElementById('headerActions').classList.remove('hidden');
}

function showUploadSection() {
    document.getElementById('mainSection').classList.add('hidden');
    document.getElementById('uploadSection').classList.remove('hidden');
    document.getElementById('headerActions').classList.add('hidden');
}

function downloadReport() {
    window.location.href = '/api/admin/export-excel';
}

async function confirmClosePeriod() {
    const shouldDownload = confirm("⚠️ DİKKAT: Ödeme sezonu kapatıldığında veritabanındaki TÜM VERİLER SIFIRLANACAKTIR.\n\nKapatmadan önce güncel maaş ödeme Excel raporunu indirmek ister misiniz?\n\n[Tamam]: Önce Raporu İndir, Sonra Dönemi Bitir\n[İptal]: İndirmeden Devam Et / İptal Et");

    if (shouldDownload) {
        window.location.href = '/api/admin/export-excel';
        setTimeout(async () => {
            if (confirm("Rapor indirmesi başlatıldı. Ödeme sezonunu tamamen kapatıp tüm sayfaları sıfırlamak istediğinize emin misiniz?")) {
                await executeClosePeriod();
            }
        }, 1500);
    } else {
        if (confirm("Raporu İNDİRMEDEN dönemi tamamen kapatmak ve tüm sayfaları sıfırlamak istediğinize emin misiniz?")) {
            await executeClosePeriod();
        }
    }
}

async function executeClosePeriod() {
    try {
        await apiPost('/api/admin/close-period');
        showToast('Ödeme dönemi kapatıldı.', 'info');
        if (refreshTimer) clearInterval(refreshTimer);
        setTimeout(() => {
            window.location.reload();
        }, 1000);
    } catch (err) {
        showToast(err.message, 'error');
    }
}



// ── Sıradakini Çağır ──
async function callNext() {
    const btn = document.getElementById('callNextBtn');
    btn.disabled = true;
    btn.textContent = '⏳ Çağrılıyor...';

    try {
        const result = await apiPost('/api/admin/call-next');
        currentQueueId = result.queue_id;
        showProcessingCard(result);
        loadQueueList();
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = '📢 SIRADAKİNİ ÇAĞIR';
    }
}

function showProcessingCard(data) {
    document.getElementById('emptyProcessing').classList.add('hidden');
    const card = document.getElementById('processingCard');
    card.classList.remove('hidden');
    card.classList.add('animate-slide-up');

    document.getElementById('procQueueNumber').textContent = data.queue_number || '—';
    document.getElementById('procName').textContent = data.employee_name || data.full_name || '—';
    document.getElementById('procAmount').textContent = data.amount != null ? `₺${Number(data.amount).toLocaleString('tr-TR', { minimumFractionDigits: 2 })}` : '—';
    document.getElementById('procPageNo').textContent = data.page_no != null ? data.page_no : '—';
    document.getElementById('procLineNo').textContent = data.line_no != null ? data.line_no : '—';
    document.getElementById('procTc').textContent = data.tc_last4 ? `****${data.tc_last4}` : '—';
}

// ── Ödendi ──
async function markPaid() {
    if (!currentQueueId) return;
    try {
        await apiPost(`/api/admin/mark-paid/${currentQueueId}`);
        showToast('Ödeme kaydedildi ✅', 'success');
        document.getElementById('processingCard').classList.add('hidden');
        document.getElementById('emptyProcessing').classList.remove('hidden');
        currentQueueId = null;
        refreshAll();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// ── Atla ──
async function skipCurrent() {
    if (!currentQueueId) return;
    try {
        await apiPost(`/api/admin/skip/${currentQueueId}`);
        showToast('Kişi atlandı ⏭', 'info');
        document.getElementById('processingCard').classList.add('hidden');
        document.getElementById('emptyProcessing').classList.remove('hidden');
        currentQueueId = null;
        refreshAll();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// ── Belirli Kişiyi Çağır ──
async function callSpecific(queueId) {
    try {
        const result = await apiPost(`/api/admin/call-specific/${queueId}`);
        currentQueueId = result.queue_id;
        showProcessingCard(result);
        loadQueueList();
        showToast('Kişi çağrıldı', 'info');
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// ── Anında Öde ──
async function instantPay(employeeId) {
    try {
        const result = await apiPost(`/api/admin/instant-pay/${employeeId}`);
        showToast(`${result.employee_name} — Ödeme yapıldı ✅`, 'success');

        // Kısa süre sayfa/satır bilgisini göster
        showProcessingCard(result);
        setTimeout(() => {
            document.getElementById('processingCard').classList.add('hidden');
            document.getElementById('emptyProcessing').classList.remove('hidden');
        }, 5000);

        refreshAll();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// ── Kişi Bilgilerini Ekranda Görüntüle ──
function previewEmployee(data, queueId = null) {
    showProcessingCard(data);
    currentQueueId = queueId;
    showToast(`${data.employee_name || data.full_name} bilgileri ekrana getirildi.`, 'info');
}


// ── Listeler ──
async function loadQueueList() {
    try {
        const list = await apiGet('/api/admin/queue-list');
        const container = document.getElementById('queueList');

        if (list.length === 0) {
            container.innerHTML = '<div class="empty-state py-8"><p class="text-sm text-slate-400">Sırada kimse yok</p></div>';
            return;
        }

        container.innerHTML = list.map(item => `
            <div class="list-item flex items-center justify-between p-2 hover:bg-slate-50 rounded-lg">
                <div class="flex items-center gap-3 cursor-pointer" onclick='previewQueueItem(${JSON.stringify(item).replace(/'/g, "&apos;")})'>
                    <span class="font-bold text-blue-600 text-lg">${item.queue_number}</span>
                    <div>
                        <p class="font-semibold text-sm hover:text-blue-600 transition-colors">${item.employee_name}</p>
                        <span class="badge ${item.status === 'CALLED' ? 'badge-called' : 'badge-waiting'} text-xs">${item.status === 'CALLED' ? 'Çağrıldı' : 'Bekliyor'}</span>
                    </div>
                </div>
                <div class="flex items-center gap-1">
                    <button onclick='previewQueueItem(${JSON.stringify(item).replace(/'/g, "&apos;")})' class="btn btn-outline text-xs py-1 px-2" title="Ekranda Görüntüle">👁️ Gör</button>
                    ${item.status === 'WAITING' ? `<button onclick="callSpecific(${item.queue_id})" class="btn btn-primary text-xs py-1 px-2">Çağır</button>` : ''}
                </div>
            </div>
        `).join('');
    } catch { }
}

function previewQueueItem(item) {
    previewEmployee(item, item.queue_id);
}

async function loadNoQueueList(search = '') {
    try {
        const list = await apiGet(`/api/admin/no-queue-list?q=${encodeURIComponent(search)}`);
        const container = document.getElementById('noQueueList');

        if (list.length === 0) {
            container.innerHTML = '<div class="empty-state py-8"><p class="text-sm text-slate-400">Çalışan bulunamadı</p></div>';
            return;
        }

        container.innerHTML = list.map(item => `
            <div class="list-item flex items-center justify-between p-2 hover:bg-slate-50 rounded-lg">
                <div class="cursor-pointer" onclick='previewNoQueueItem(${JSON.stringify(item).replace(/'/g, "&apos;")})'>
                    <p class="font-semibold text-sm hover:text-blue-600 transition-colors">${item.full_name}</p>
                    <p class="text-xs text-slate-400">TC: ****${item.tc_last4} · Sayfa:${item.page_no} / Satır:${item.line_no}</p>
                </div>
                <div class="flex items-center gap-1">
                    <button onclick='previewNoQueueItem(${JSON.stringify(item).replace(/'/g, "&apos;")})' class="btn btn-outline text-xs py-1 px-2" title="Ekranda Görüntüle">👁️ Gör</button>
                    <button onclick="instantPay(${item.employee_id})" class="btn btn-success text-xs py-1 px-2">Anında Öde</button>
                </div>
            </div>
        `).join('');
    } catch { }
}

function previewNoQueueItem(item) {
    currentQueueId = null; // Sıra numarası henüz yok
    document.getElementById('emptyProcessing').classList.add('hidden');
    const card = document.getElementById('processingCard');
    card.classList.remove('hidden');
    card.classList.add('animate-slide-up');

    document.getElementById('procQueueNumber').textContent = '—';
    document.getElementById('procName').textContent = item.full_name;
    document.getElementById('procAmount').textContent = `₺${Number(item.amount).toLocaleString('tr-TR', { minimumFractionDigits: 2 })}`;
    document.getElementById('procPageNo').textContent = item.page_no;
    document.getElementById('procLineNo').textContent = item.line_no;
    document.getElementById('procTc').textContent = `****${item.tc_last4}`;

    // İşlem yapabilmek için geçici buton davranışı ekleyelim veya hazır bulunsun
    window.lastSelectedEmployeeId = item.employee_id;
}


// ── Tab'lar ──
function switchTab(tab) {
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.tab === tab));
    document.getElementById('queueListPanel').classList.toggle('hidden', tab !== 'queue');
    document.getElementById('noQueueListPanel').classList.toggle('hidden', tab !== 'noqueue');
}

// ── Arama ──
function setupSearch() {
    document.getElementById('searchInput').addEventListener('input', (e) => {
        clearTimeout(searchDebounce);
        searchDebounce = setTimeout(() => {
            const q = e.target.value.trim();
            loadNoQueueList(q);
        }, 300);
    });
}

// ── İstatistikler ──
async function updateStats(stats) {
    document.getElementById('statTotal').textContent = stats.total_employees || 0;
    document.getElementById('statQueue').textContent = stats.in_queue || 0;
    document.getElementById('statPaid').textContent = stats.paid || 0;
    document.getElementById('statPending').textContent = stats.pending || 0;
}

// ── Otomatik Yenileme ──
function refreshAll() {
    loadQueueList();
    loadNoQueueList(document.getElementById('searchInput').value.trim());
    apiGet('/api/admin/stats').then(updateStats).catch(() => { });
}

function startAutoRefresh() {
    refreshTimer = setInterval(refreshAll, 10000); // 10sn
}
