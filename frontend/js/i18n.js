/**
 * Çoklu Dil Desteği (i18n) — Türkçe ve Arapça
 */
const translations = {
    tr: {
        appTitle: "Maaş Sıra Sistemi",
        appSubtitle: "Sıra numaranızı alın ve bekleme salonunda rahatça bekleyin",
        formTitle: "Sıra Al",
        formSubtitle: "Bilgilerinizi girerek sıra numaranızı alabilirsiniz",
        labelFullName: "Ad Soyad",
        placeholderFullName: "Adınız ve Soyadınız",
        labelTcLast4: "TC Son 4 Hane",
        placeholderTcLast4: "örn: 1234",
        btnTakeNumber: "Sıra Al",
        btnLoading: "İşleniyor...",
        trackTitle: "Sıra Takibi",
        yourNumber: "Sıra Numaranız",
        currentServing: "Şu An İşlem Gören",
        noOneServing: "—",
        aheadCount: "Önünüzdeki Kişi",
        estimatedWait: "Tahmini Bekleme",
        minutes: "dakika",
        seconds: "saniye",
        person: "kişi",
        statusWaiting: "Sıranız Bekleniyor",
        statusCalled: "SIRA SİZDE!",
        statusCalledMsg: "Lütfen vezneye gidin",
        statusCompleted: "Ödeme Yapılmıştır",
        statusCompletedMsg: "İşleminiz tamamlandı. İyi günler!",
        statusSkipped: "Sıranız Atlandı",
        statusSkippedMsg: "Lütfen vezneden bilgi alın.",
        connectionPolling: "Güncelleme bekleniyor...",
        connectionLive: "Canlı bağlantı aktif",
        connectionError: "Bağlantı koptu, yeniden deneniyor...",
        errorNotFound: "Çalışan bulunamadı. Lütfen bilgilerinizi kontrol edin.",
        errorAlreadyPaid: "Maaşınız zaten ödenmiştir.",
        errorNoActivePeriod: "Henüz ödeme sezonu başlatılmamıştır.",
        errorGeneral: "Bir hata oluştu. Lütfen tekrar deneyin.",
        footerText: "Lütfen sıranız geldiğinde vezneye gidiniz",
        btnLeaveQueue: "Çıkış",
        confirmLeaveQueue: "Sıradan çıkmak istediğinize emin misiniz? Sıranız iptal edilecektir.",
        noActivePeriodTitle: "Ödeme Sezonu Kapalı",
        noActivePeriodMsg: "Şu anda aktif bir ödeme dönemi bulunmamaktadır. Lütfen veznenin yeni dönemi başlatmasını bekleyin."
    },
    ar: {
        appTitle: "نظام ترتيب الرواتب",
        appSubtitle: "احصل على رقم دورك وانتظر بارتياح في صالة الانتظار",
        formTitle: "خذ رقمك",
        formSubtitle: "يمكنك الحصول على رقم الدور عن طريق إدخال معلوماتك",
        labelFullName: "الاسم الكامل",
        placeholderFullName: "اسمك ولقبك",
        labelTcLast4: "آخر 4 أرقام من الهوية",
        placeholderTcLast4: "مثال: 1234",
        btnTakeNumber: "خذ رقمك",
        btnLoading: "جاري المعالجة...",
        trackTitle: "تتبع الدور",
        yourNumber: "رقم دورك",
        currentServing: "الرقم الحالي",
        noOneServing: "—",
        aheadCount: "عدد الأشخاص أمامك",
        estimatedWait: "وقت الانتظار المتوقع",
        minutes: "دقيقة",
        seconds: "ثانية",
        person: "شخص",
        statusWaiting: "في انتظار دورك",
        statusCalled: "!دورك الآن",
        statusCalledMsg: "يرجى التوجه إلى الصندوق",
        statusCompleted: "تم الدفع",
        statusCompletedMsg: "اكتملت معاملتك. يوماً سعيداً!",
        statusSkipped: "تم تخطي دورك",
        statusSkippedMsg: "يرجى الاستفسار من الصندوق.",
        connectionPolling: "في انتظار التحديث...",
        connectionLive: "الاتصال المباشر نشط",
        connectionError: "انقطع الاتصال، جاري إعادة المحاولة...",
        errorNotFound: "لم يتم العثور على الموظف. يرجى التحقق من معلوماتك.",
        errorAlreadyPaid: "تم دفع راتبك بالفعل.",
        errorNoActivePeriod: "لم يتم بدء فترة الدفع بعد.",
        errorGeneral: "حدث خطأ. يرجى المحاولة مرة أخرى.",
        footerText: "يرجى التوجه إلى الصندوق عند حلول دورك",
        btnLeaveQueue: "خروج",
        confirmLeaveQueue: "هل أنت تأكد من رغبتك في الخروج من الدور؟ سيتم إلغاء دورك.",
        noActivePeriodTitle: "فترة الدفع مغلقة",
        noActivePeriodMsg: "لا توجد فترة دفع نشطة حالياً. يرجى الانتظار حتى يبدأ الصندوق فترة جديدة."
    }

};

let currentLang = localStorage.getItem('queue_lang') || 'tr';

function t(key) {
    return translations[currentLang]?.[key] || translations['tr']?.[key] || key;
}

function setLanguage(lang) {
    currentLang = lang;
    localStorage.setItem('queue_lang', lang);
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.documentElement.lang = lang;
    document.querySelectorAll('.lang-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.lang === lang);
    });
    document.querySelectorAll('[data-i18n]').forEach(el => {
        el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
        el.placeholder = t(el.dataset.i18nPlaceholder);
    });
    if (typeof onLanguageChange === 'function') onLanguageChange(lang);
}

function getCurrentLang() { return currentLang; }
function initLanguage() { setLanguage(currentLang); }
