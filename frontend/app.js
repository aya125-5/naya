/**
 * Naya (نايا) — Frontend Application
 * Arabic-first, RTL-default, mobile-first SPA
 * No third-party trackers. Session-only chat history.
 */

'use strict';

/* =====================================================
   CONFIG
   ===================================================== */

const API = (location.protocol === 'file:' || ['5173', '3000'].includes(location.port))
  ? 'http://localhost:8000'
  : '';   // same origin: nginx proxies /api and /health to the backend

const PLACEHOLDER = '—';

// Current language state
let currentLang = 'ar';

// Categories cache
let categoriesCache = [];

// Last detector result (for "get help" action)
let lastDetectorResult = null;

// Chat history (session-only, never persisted)
let chatHistory = [];

// Currently streaming
let isStreaming = false;

/* =====================================================
   TRANSLATIONS
   ===================================================== */

const T = {
  ar: {
    // Nav
    home: 'الرئيسية', detector: 'فحص الصور', agent: 'المساعد',
    cases: 'الحالات', awareness: 'مكتبة الوعي', support: 'دليل الدعم', privacy: 'الخصوصية',
    quickExit: 'خروج سريع', switchLang: 'EN',

    // Home
    homeEyebrow: 'منصة دعم آمنة للنساء في مصر',
    homeTitle: 'صوتك مسموع، <br>وإنتِ مش لوحدك.',
    homeSub: 'نايا بتقدر تساعدك في الابتزاز الإلكتروني، التحرش الرقمي، الديب فيك، وغيرها — بسرية تامة، من غير حكم، وبمعلومات قانونية موثوقة.',
    heroCta1: '💬 ابدئي المحادثة',
    heroCta2: '🔍 فحص صورة',
    privacyBanner: '<strong>خصوصيتك أولويتنا:</strong> لا يتم حفظ أي صور أو محادثات على السيرفر. المحادثة تُحذف بمجرد إغلاق المتصفح.',
    fc1Title: 'فحص الصور', fc1Desc: 'اكتشفي إذا كانت الصورة معدلة أو "ديب فيك" بتقنية الذكاء الاصطناعي',
    fc2Title: 'المساعد الذكي', fc2Desc: 'تحدثي مع مساعدنا الآمن — هيرد عليكِ بشكل سري وبخطوات عملية',
    fc3Title: 'الحالات الموثقة', fc3Desc: 'حالات موثقة وحقيقية من مصر لتفهمي حقوقك القانونية',
    fc4Title: 'مكتبة الوعي', fc4Desc: 'موارد توعوية وخطوات حماية موثقة من مصادر موثوقة',
    fc5Title: 'دليل الدعم', fc5Desc: 'منظمات ودعم قانوني متخصص — مع بيانات الاتصال المتحقق منها',
    fc6Title: 'الخصوصية', fc6Desc: 'كيف نحمي بياناتك وما التزاماتنا تجاهك',

    // Detector
    detEyebrow: 'TruthLens',
    detTitle: 'فحص الصور — كشف التلاعب',
    detDesc: 'ارفعي صورة لفحصها. لن يتم حفظها — تُحذف فوراً بعد التحليل. هذا الفحص استشاري وليس إثباتاً جنائياً.',
    detDisclaimer: '<strong>تنبيه:</strong> لا ترفعي صورة شخص آخر بدون موافقته. النموذج مخصص لفحص وجوه البشر فقط. النتيجة استرشادية وليست دليلاً قانونياً.',
    uploadPrompt: 'اسحبي الصورة هنا أو اضغطي للاختيار',
    uploadHint: 'JPEG, PNG, WebP — الحد الأقصى 10 MB',
    consentText: 'أؤكد أن هذه الصورة ملكي أو لدي إذن برفعها، وأفهم أن النتيجة استرشادية وليست إثباتاً قانونياً. أوافق على الحذف الفوري للصورة بعد التحليل.',
    clearBtn: '🗑️ إزالة الصورة',
    analyzeBtn: '🔍 فحص الصورة',
    analyzingBtn: '⏳ جاري الفحص...',
    helpBtn: '💬 اطلبي المساعدة بشأن هذه النتيجة',
    resultPlaceholder: 'ارفعي صورة لرؤية نتيجة التحليل هنا',
    confLabel: 'درجة التلاعب التقديرية',
    detLegalText: 'هذا الفحص لا يُعد إثباتاً جنائياً. الابتزاز جريمة بغض النظر عن أصل الصورة.',
    gradcamNote: '🌡️ الخريطة الحرارية تُظهر المناطق التي أثارت انتباه النموذج.',
    facesDetected: (n) => `وجوه مكتشفة: ${n}`,
    verdicts: {
      likely_fake: { title: 'مؤشرات قوية على تلاعب في الوجه', desc: 'وجد الفحص مؤشرات قوية على تعديل في ملامح الوجه وفق بيانات تدريب النموذج. هذا فحص استرشادي وليس إثباتًا جنائيًا.' },
      likely_real: { title: 'لم تُرصد مؤشرات واضحة على تلاعب', desc: 'لم يجد النموذج مؤشرات واضحة على تلاعب بالوجه. هذا لا يعني أن الموقف آمن؛ الابتزاز جريمة في كل الأحوال.' },
      no_face_detected: { title: 'لم يتم رصد وجه واضح', desc: 'لم يتمكن النموذج من تحديد وجه واضح في الصورة تلقائياً. النموذج مخصص لتحليل الوجوه فقط.' },
      inconclusive: { title: 'نتيجة غير حاسمة', desc: 'النموذج لم يستطع ترجيح التزييف أو الأصالة بدقة كافية. يُنصح بمراجعة فحص بشري متخصص.' },
    },

    // Agent
    agentEyebrow: 'المساعد الذكي',
    agentTitle: 'تحدثي معنا — سري وآمن',
    agentDesc: 'المساعد هنا لمساعدتك بخطوات عملية وموارد موثوقة. لا حكم، لا تخزين للمحادثة.',
    welcomeMsg: 'أهلاً 💜 أنا نايا، مساعدتك الآمنة. اسأليني عن أي موقف تمرين بيه — هكون معاكِ خطوة بخطوة.\n\n⚠️ لو في خطر فوري، اطلبي مساعدة الطوارئ المحلية فورًا، وشوفي «دليل الدعم» للجهات الموثقة.',
    chatPlaceholder: 'اكتبي رسالتك هنا...',
    sendBtn: '➤',
    sidebarSafetyTitle: '🆘 في حالة الخطر الفوري',
    sidebarSafetyText: 'إذا كنتِ في خطر فوري، اطلبي مساعدة الطوارئ المحلية فورًا، واطّلعي على «دليل الدعم» للجهات الموثقة.',
    sidebarPrivacyTitle: '🔒 خصوصيتك',
    sidebarPrivacyList: ['المحادثة لا تُحفظ على السيرفر', 'تُحذف عند إغلاق المتصفح', 'لا تتشاركي تفاصيل شخصية حساسة', 'المساعد لا يطلب صور أو ملفات'],
    errorMsg: '⚠️ حدث خطأ في الاتصال. يرجى المحاولة مرة أخرى.',
    sendError: '⚠️ تعذر إرسال الرسالة. تأكدي من الاتصال بالإنترنت وحاولي مرة أخرى.',

    // Cases
    casesEyebrow: 'حالات موثقة',
    casesTitle: 'الحالات الموثقة',
    casesDesc: 'حالات حقيقية من مصر، موثقة من مصادر موثوقة. الأسماء الشخصية محجوبة حماية للخصوصية.',
    triggerWarning: '⚠️ <strong>تحذير:</strong> هذه الحالات قد تحتوي على محتوى مؤلم. ضعي علامة هنا للمتابعة وتأكيدي أنك في حالة نفسية جيدة.',
    caseFilterAll: 'كل الفئات',
    noCasesFound: 'لا توجد حالات موثقة لهذه الفئة حتى الآن.',
    casesLoading: 'جاري تحميل الحالات...',
    caseSource: 'المصدر',
    caseStatus: 'الحالة القانونية',
    caseDate: 'السنة',
    caseType: 'النوع',
    redactionNotice: '🔒 اسم الضحية محجوب حفاظاً على الخصوصية',

    // Awareness
    awarenessEyebrow: 'مكتبة الوعي',
    awarenessTitle: 'موارد التوعية والحماية',
    awarenessDesc: 'موارد موثقة من مصادر موثوقة لمساعدتك في فهم حقوقك وحماية نفسك.',
    awarenessFilterAll: 'كل الفئات',
    awarenessLoading: 'جاري تحميل الموارد...',
    noAwarenessFound: 'لا توجد موارد توعوية لهذه الفئة.',
    safetySteps: 'خطوات الحماية',
    resourceSource: 'المصدر',

    // Support
    supportEyebrow: 'دليل الدعم',
    supportTitle: 'منظمات الدعم والمساعدة',
    supportDesc: 'منظمات ومراكز دعم متخصصة. بيانات الاتصال متحقق منها. تواصلي مع من تثقين فيه.',
    supportVerifiedNote: 'جميع بيانات الاتصال متحقق منها بتاريخ نوفمبر 2026. إذا واجهت مشكلة في التواصل، أبلغينا.',
    supportLoading: 'جاري تحميل دليل الدعم...',
    noSupportFound: 'لا توجد منظمات في هذه الفئة.',
    verifiedDate: 'آخر تحقق',
    services: 'الخدمات',
    contact: 'التواصل',
    phone: '📞 هاتف', email: '✉️ بريد', website: '🌐 موقع',
    hotline: '🆘 خط ساخن',

    // Privacy
    privacyEyebrow: 'الخصوصية والأمان',
    privacyTitle: 'سياسة الخصوصية والتزاماتنا',

    // Footer
    footerDesc: 'منصة دعم للنساء في مصر',
    footerLegal: 'المعلومات هنا لأغراض توعوية فقط. في الطوارئ اطلبي مساعدة الطوارئ المحلية.',
  },

  en: {
    // Nav
    home: 'Home', detector: 'Detector', agent: 'Support Chat',
    cases: 'Cases', awareness: 'Awareness', support: 'Support', privacy: 'Privacy',
    quickExit: 'Quick Exit', switchLang: 'عربي',

    // Home
    homeEyebrow: 'Safe support platform for women in Egypt',
    homeTitle: 'Your voice matters. <br>You are not alone.',
    homeSub: 'Naya can help you with cyberblackmail, digital harassment, deepfakes, and more — in full confidentiality, without judgment, with verified legal resources.',
    heroCta1: '💬 Start a Conversation',
    heroCta2: '🔍 Check an Image',
    privacyBanner: '<strong>Your privacy comes first:</strong> No images or conversations are stored on the server. Chat is deleted when you close the browser.',
    fc1Title: 'Image Detector', fc1Desc: 'Find out if an image has been manipulated or deepfaked using AI analysis',
    fc2Title: 'Support Chat', fc2Desc: 'Talk to our safe assistant — private, non-judgmental, with practical steps',
    fc3Title: 'Documented Cases', fc3Desc: 'Real documented cases from Egypt to understand your legal rights',
    fc4Title: 'Awareness Library', fc4Desc: 'Verified resources and protection steps from trusted sources',
    fc5Title: 'Support Directory', fc5Desc: 'Specialized organizations and legal support — with verified contact info',
    fc6Title: 'Privacy', fc6Desc: 'How we protect your data and what we commit to',

    // Detector
    detEyebrow: 'TruthLens',
    detTitle: 'Image Analysis — Deepfake Detection',
    detDesc: 'Upload an image to analyze it. It will not be stored — deleted immediately after analysis. This screening is advisory, not forensic proof.',
    detDisclaimer: '<strong>Notice:</strong> Do not upload someone else\'s image without their consent. The model analyzes human faces only. Results are advisory and not legal evidence.',
    uploadPrompt: 'Drag an image here or click to select',
    uploadHint: 'JPEG, PNG, WebP — Maximum 10 MB',
    consentText: 'I confirm this image belongs to me or I have permission to upload it, and I understand the result is advisory and not legal proof. I agree to immediate deletion after analysis.',
    clearBtn: '🗑️ Remove Image',
    analyzeBtn: '🔍 Analyze Image',
    analyzingBtn: '⏳ Analyzing...',
    helpBtn: '💬 Get help with this result',
    resultPlaceholder: 'Upload an image to see the analysis result here',
    confLabel: 'Estimated manipulation score',
    detLegalText: 'This screening is not forensic proof. Blackmail is a crime regardless of image authenticity.',
    gradcamNote: '🌡️ The heatmap shows areas the model focused on.',
    facesDetected: (n) => `Faces detected: ${n}`,
    verdicts: {
      likely_fake: { title: 'Strong signs of facial manipulation', desc: 'The screening found strong signs of facial manipulation based on the model\'s training data. This is an advisory aid, not forensic proof.' },
      likely_real: { title: 'No clear signs of manipulation found', desc: 'The model found no clear signs of facial manipulation. This does not mean the situation is safe; blackmail is a crime either way.' },
      no_face_detected: { title: 'No Face Detected', desc: 'The system could not detect a clear human face in the image. The detector analyzes faces only.' },
      inconclusive: { title: 'Inconclusive Result', desc: 'The model could not decisively determine authenticity. Expert human review is recommended.' },
    },

    // Agent
    agentEyebrow: 'Support Chat',
    agentTitle: 'Talk to Us — Safe & Private',
    agentDesc: 'The assistant is here to help with practical steps and verified resources. No judgment, no conversation storage.',
    welcomeMsg: 'Hello 💜 I\'m Naya, your safe support assistant. Tell me about your situation and I\'ll guide you step by step.\n\n⚠️ If you are in immediate danger, contact local emergency services right away, and see the Support Directory for verified organizations.',
    chatPlaceholder: 'Type your message here...',
    sendBtn: '➤',
    sidebarSafetyTitle: '🆘 Immediate Danger',
    sidebarSafetyText: 'If you are in immediate danger, contact local emergency services right away and see the Support Directory for verified organizations.',
    sidebarPrivacyTitle: '🔒 Your Privacy',
    sidebarPrivacyList: ['Chat is not stored on the server', 'Deleted when you close the browser', 'Do not share sensitive personal details', 'The assistant never asks for images or files'],
    errorMsg: '⚠️ Connection error. Please try again.',
    sendError: '⚠️ Failed to send. Check your connection and try again.',

    // Cases
    casesEyebrow: 'Documented Cases',
    casesTitle: 'Documented Cases',
    casesDesc: 'Real cases from Egypt, documented from verified sources. Personal names are redacted to protect privacy.',
    triggerWarning: '⚠️ <strong>Content Warning:</strong> These cases may contain distressing content. Check here to proceed and confirm you are in a good mental state.',
    caseFilterAll: 'All Categories',
    noCasesFound: 'No documented cases for this category yet.',
    casesLoading: 'Loading cases...',
    caseSource: 'Source',
    caseStatus: 'Legal Status',
    caseDate: 'Year',
    caseType: 'Type',
    redactionNotice: '🔒 Victim name redacted to protect privacy',

    // Awareness
    awarenessEyebrow: 'Awareness Library',
    awarenessTitle: 'Awareness & Protection Resources',
    awarenessDesc: 'Verified resources from trusted sources to help you understand your rights and protect yourself.',
    awarenessFilterAll: 'All Categories',
    awarenessLoading: 'Loading resources...',
    noAwarenessFound: 'No awareness resources for this category.',
    safetySteps: 'Protection Steps',
    resourceSource: 'Source',

    // Support
    supportEyebrow: 'Support Directory',
    supportTitle: 'Support Organizations',
    supportDesc: 'Specialized support organizations and centers. Contact info is verified. Reach out to whoever you trust.',
    supportVerifiedNote: 'All contact details verified as of November 2026. If you encounter contact issues, please let us know.',
    supportLoading: 'Loading support directory...',
    noSupportFound: 'No organizations found.',
    verifiedDate: 'Last Verified',
    services: 'Services',
    contact: 'Contact',
    phone: '📞 Phone', email: '✉️ Email', website: '🌐 Website',
    hotline: '🆘 Hotline',

    // Privacy
    privacyEyebrow: 'Privacy & Security',
    privacyTitle: 'Privacy Policy & Our Commitments',

    // Footer
    footerDesc: 'Support platform for women in Egypt',
    footerLegal: 'Information here is for awareness purposes only. In an emergency, contact local emergency services.',
  }
};

/* =====================================================
   NAVIGATION
   ===================================================== */

function navigate(page) {
  // Hide all pages
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  // Show target
  const target = document.getElementById('page-' + page);
  if (target) {
    target.classList.add('active');
    target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: false });
  }
  // Update nav buttons
  document.querySelectorAll('.nav-links button[data-page]').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.page === page);
  });
  // Close hamburger
  const navMenu = document.getElementById('nav-menu');
  navMenu.classList.remove('open');
  document.getElementById('hamburger-btn').setAttribute('aria-expanded', 'false');

  // Lazy load data for pages
  if (page === 'cases') loadCases();
  if (page === 'awareness') loadAwareness();
  if (page === 'support') loadSupport();

  // Scroll to top
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

/* =====================================================
   LANGUAGE TOGGLE
   ===================================================== */

function toggleLang() {
  currentLang = currentLang === 'ar' ? 'en' : 'ar';
  applyLang();
}

function applyLang() {
  const html = document.documentElement;
  const body = document.body;
  const t = T[currentLang];

  if (currentLang === 'en') {
    html.setAttribute('lang', 'en');
    html.setAttribute('dir', 'ltr');
    body.classList.add('en');
  } else {
    html.setAttribute('lang', 'ar');
    html.setAttribute('dir', 'rtl');
    body.classList.remove('en');
  }

  // Language toggle button
  document.getElementById('lang-toggle').textContent = t.switchLang;

  // Quick exit
  document.querySelectorAll('.ar-text').forEach(el => { el.style.display = currentLang === 'ar' ? '' : 'none'; });
  document.querySelectorAll('.en-text').forEach(el => { el.style.display = currentLang === 'en' ? '' : 'none'; });

  // Nav
  document.querySelectorAll('.nav-ar').forEach(el => { el.style.display = currentLang === 'ar' ? '' : 'none'; });
  document.querySelectorAll('.nav-en').forEach(el => { el.style.display = currentLang === 'en' ? '' : 'none'; });

  // Skip link
  document.getElementById('skip-link').textContent = currentLang === 'ar' ? 'الانتقال للمحتوى' : 'Skip to content';

  // Home
  setText('home-eyebrow', t.homeEyebrow);
  setHTML('home-title', t.homeTitle);
  setText('home-sub', t.homeSub);
  document.getElementById('hero-cta1').textContent = t.heroCta1;
  document.getElementById('hero-cta2').textContent = t.heroCta2;
  setHTML('privacy-banner-text', t.privacyBanner);
  setText('fc1-title', t.fc1Title); setText('fc1-desc', t.fc1Desc);
  setText('fc2-title', t.fc2Title); setText('fc2-desc', t.fc2Desc);
  setText('fc3-title', t.fc3Title); setText('fc3-desc', t.fc3Desc);
  setText('fc4-title', t.fc4Title); setText('fc4-desc', t.fc4Desc);
  setText('fc5-title', t.fc5Title); setText('fc5-desc', t.fc5Desc);
  setText('fc6-title', t.fc6Title); setText('fc6-desc', t.fc6Desc);

  // Detector
  setText('det-eyebrow', t.detEyebrow);
  setText('detector-title', t.detTitle);
  setText('det-desc', t.detDesc);
  setHTML('det-disclaimer', t.detDisclaimer);
  setText('upload-prompt', t.uploadPrompt);
  setText('upload-hint', t.uploadHint);
  setText('consent-text', t.consentText);
  document.getElementById('clear-btn').textContent = t.clearBtn;
  document.getElementById('analyze-btn-text').textContent = t.analyzeBtn;
  document.getElementById('help-btn-text').textContent = t.helpBtn;
  setText('result-placeholder-text', t.resultPlaceholder);
  setText('conf-label', t.confLabel);
  setText('det-legal-text', t.detLegalText);

  // Agent
  setText('agent-eyebrow', t.agentEyebrow);
  setText('agent-title', t.agentTitle);
  setText('agent-desc', t.agentDesc);
  document.getElementById('chat-input').placeholder = t.chatPlaceholder;
  setText('sidebar-safety-title', t.sidebarSafetyTitle);
  setText('sidebar-safety-text', t.sidebarSafetyText);
  setText('sidebar-privacy-title', t.sidebarPrivacyTitle);
  const sidebarList = document.getElementById('sidebar-privacy-list');
  if (sidebarList) {
    sidebarList.innerHTML = t.sidebarPrivacyList.map(item => `<li>${item}</li>`).join('');
    sidebarList.style.paddingRight = currentLang === 'ar' ? '1.2rem' : '0';
    sidebarList.style.paddingLeft = currentLang === 'en' ? '1.2rem' : '0';
  }

  // Cases
  setText('cases-eyebrow', t.casesEyebrow);
  setText('cases-title', t.casesTitle);
  setText('cases-desc', t.casesDesc);
  setHTML('trigger-text', t.triggerWarning);
  const caseFilterAll = document.getElementById('case-filter-all');
  if (caseFilterAll) caseFilterAll.textContent = t.caseFilterAll;

  // Awareness
  setText('awareness-eyebrow', t.awarenessEyebrow);
  setText('awareness-title', t.awarenessTitle);
  setText('awareness-desc', t.awarenessDesc);
  const awarenessFilterAll = document.getElementById('awareness-filter-all');
  if (awarenessFilterAll) awarenessFilterAll.textContent = t.awarenessFilterAll;

  // Support
  setText('support-eyebrow', t.supportEyebrow);
  setText('support-title', t.supportTitle);
  setText('support-desc', t.supportDesc);
  setText('support-verified-note', t.supportVerifiedNote);

  // Privacy
  setText('privacy-eyebrow', t.privacyEyebrow);
  setText('privacy-title', t.privacyTitle);

  // Footer
  setText('footer-desc', t.footerDesc);
  setText('footer-legal', t.footerLegal);
}

function setText(id, text) {
  const el = document.getElementById(id);
  if (el) el.textContent = text;
}
function setHTML(id, html) {
  const el = document.getElementById(id);
  if (el) el.innerHTML = html;
}

/* =====================================================
   QUICK EXIT
   ===================================================== */

function quickExit() {
  // Replace current page with Google, clear history
  window.location.replace('https://www.google.com');
}

// Keyboard shortcut: Escape
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && e.shiftKey) quickExit();
});

/* =====================================================
   HAMBURGER
   ===================================================== */

document.getElementById('hamburger-btn').addEventListener('click', function () {
  const navMenu = document.getElementById('nav-menu');
  const isOpen = navMenu.classList.toggle('open');
  this.setAttribute('aria-expanded', isOpen);
  this.textContent = isOpen ? '✕' : '☰';
});

/* =====================================================
   CATEGORIES
   ===================================================== */

async function loadCategories() {
  try {
    const res = await fetch(`${API}/api/categories`);
    if (!res.ok) return;
    categoriesCache = await res.json();

    // Populate filter selects
    const selects = ['case-category-filter', 'awareness-filter'];
    selects.forEach(id => {
      const el = document.getElementById(id);
      if (!el) return;
      const allOpt = el.querySelector('option[value=""]');
      el.innerHTML = '';
      if (allOpt) el.appendChild(allOpt);
      categoriesCache.forEach(cat => {
        const opt = document.createElement('option');
        opt.value = cat;
        opt.textContent = cat;
        el.appendChild(opt);
      });
    });
  } catch (err) {
    console.warn('Could not load categories:', err);
  }
}

/* =====================================================
   DEEPFAKE DETECTOR
   ===================================================== */

let selectedFile = null;

function handleFileSelect(event) {
  const file = event.target.files[0];
  if (file) selectFile(file);
}

function handleDragOver(event) {
  event.preventDefault();
  document.getElementById('drop-zone').classList.add('drag-over');
}
function handleDragLeave(event) {
  document.getElementById('drop-zone').classList.remove('drag-over');
}
function handleDrop(event) {
  event.preventDefault();
  document.getElementById('drop-zone').classList.remove('drag-over');
  const file = event.dataTransfer.files[0];
  if (file) selectFile(file);
}

function selectFile(file) {
  const allowed = ['image/jpeg', 'image/png', 'image/webp'];
  if (!allowed.includes(file.type)) {
    showDetectorError(currentLang === 'ar'
      ? 'نوع الملف غير مدعوم. يرجى رفع صورة JPEG أو PNG أو WebP.'
      : 'Unsupported file type. Please upload a JPEG, PNG, or WebP image.');
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    showDetectorError(currentLang === 'ar' ? 'حجم الصورة أكبر من 10 MB.' : 'Image exceeds 10 MB limit.');
    return;
  }
  selectedFile = file;
  const reader = new FileReader();
  reader.onload = (e) => {
    document.getElementById('preview-img').src = e.target.result;   // stays in the browser only
    document.getElementById('preview-section').style.display = '';
  };
  reader.readAsDataURL(file);
  updateAnalyzeBtn();
  hideVerdict();
}

function clearUpload() {
  selectedFile = null;
  document.getElementById('file-input').value = '';
  document.getElementById('preview-section').style.display = 'none';
  document.getElementById('preview-img').src = '';
  document.getElementById('consent-check').checked = false;
  updateAnalyzeBtn();
  hideVerdict();
}

function updateAnalyzeBtn() {
  const consent = document.getElementById('consent-check').checked;
  const hasFile = !!selectedFile;
  document.getElementById('analyze-btn').disabled = !(consent && hasFile);
}

function hideVerdict() {
  document.getElementById('verdict-section').style.display = 'none';
  document.getElementById('result-placeholder').style.display = '';
  document.getElementById('help-with-result-btn').style.display = 'none';
  const fr = document.getElementById('faces-results');
  if (fr) fr.replaceChildren();
  lastDetectorResult = null;
}

function showDetectorError(msg) {
  const col = document.getElementById('result-column');
  let errEl = document.getElementById('detector-error');
  if (!errEl) {
    errEl = document.createElement('div');
    errEl.id = 'detector-error';
    errEl.className = 'alert danger';
    errEl.style.marginTop = '1rem';
    col.appendChild(errEl);
  }
  errEl.replaceChildren();
  const icon = document.createElement('span'); icon.className = 'alert-icon'; icon.textContent = '❌';
  const text = document.createElement('span'); text.textContent = String(msg);
  errEl.append(icon, text);
  errEl.style.display = 'flex';
  setTimeout(() => { if (errEl) errEl.style.display = 'none'; }, 6000);
}

async function analyzeImage() {
  if (!selectedFile) return;
  if (!document.getElementById('consent-check').checked) return;

  const btn = document.getElementById('analyze-btn');
  const t = T[currentLang];
  btn.disabled = true;
  document.getElementById('analyze-btn-text').textContent = t.analyzingBtn;

  try {
    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('consent', 'true');

    const res = await fetch(`${API}/api/analyze`, {
      method: 'POST',
      body: formData,
    });

    const data = await res.json();

    if (!res.ok) {
      showDetectorError(data.detail || (currentLang === 'ar' ? 'خطأ في الفحص' : 'Analysis error'));
      return;
    }

    displayVerdict(data);
    lastDetectorResult = data;
    document.getElementById('help-with-result-btn').style.display = '';

  } catch (err) {
    showDetectorError(currentLang === 'ar'
      ? 'خطأ في الاتصال بالسيرفر. تأكدي من تشغيل الخادم.'
      : 'Server connection error. Make sure the backend is running.');
    console.error('Analyze error:', err);
  } finally {
    btn.disabled = false;
    document.getElementById('analyze-btn-text').textContent = T[currentLang].analyzeBtn;
    updateAnalyzeBtn();
  }
}

function displayVerdict(data) {
  const t = T[currentLang];
  const verdict = data.overall_verdict || 'inconclusive';
  const fallback = t.verdicts[verdict] || t.verdicts.inconclusive;

  document.getElementById('result-placeholder').style.display = 'none';
  document.getElementById('verdict-section').style.display = '';
  document.getElementById('verdict-card').className = 'verdict-card ' + verdict;
  document.getElementById('verdict-title').textContent = data['verdict_title_' + currentLang] || fallback.title;
  document.getElementById('verdict-description').textContent = data['verdict_description_' + currentLang] || fallback.desc;

  // Manipulation score (max over faces). Shown for every verdict; it is NOT a "confidence of being real".
  const score = typeof data.max_fake_score === 'number' ? Math.round(data.max_fake_score * 100) : null;
  const wrap = document.getElementById('conf-wrap');
  if (score !== null) {
    wrap.style.display = '';
    document.getElementById('conf-value').textContent = score + '%';
    const bar = document.getElementById('conf-bar');
    bar.style.width = score + '%';
    bar.style.background = verdict === 'likely_fake' ? 'var(--danger)' : verdict === 'likely_real' ? 'var(--success)' : 'var(--pink)';
  } else {
    wrap.style.display = 'none';
  }

  document.getElementById('faces-info').textContent = t.facesDetected(data.faces_analyzed ?? (data.faces || []).length);

  // One card per analysed face: face crop + Grad-CAM overlay (these are crops, not the full photo)
  const box = document.getElementById('faces-results');
  box.replaceChildren();
  (data.faces || []).forEach((f, i) => {
    const card = document.createElement('div');
    card.className = 'face-card';
    const h = document.createElement('div');
    h.className = 'face-card-title';
    const pct = Math.round((f.fake_score ?? 0) * 100);
    h.textContent = (currentLang === 'ar' ? `وجه ${i + 1}` : `Face ${i + 1}`) + ` — ${pct}%`;
    card.appendChild(h);
    const imgs = document.createElement('div');
    imgs.className = 'face-card-imgs';
    [['face', currentLang === 'ar' ? 'الوجه' : 'Face'], ['overlay', 'Grad-CAM']].forEach(([key, label]) => {
      const src = f.files_data && f.files_data[key];
      if (!src || !src.startsWith('data:image/png;base64,')) return;
      const fig = document.createElement('figure');
      const img = document.createElement('img');
      img.src = src; img.alt = label;
      const cap = document.createElement('figcaption');
      cap.textContent = label;
      fig.append(img, cap);
      imgs.appendChild(fig);
    });
    card.appendChild(imgs);
    box.appendChild(card);
  });
  document.getElementById('gradcam-info').textContent = (data.faces || []).length ? t.gradcamNote : '';
}

function slimDetectorResult(r) {
  if (!r) return null;
  return {
    overall_verdict: r.overall_verdict,
    max_fake_score: r.max_fake_score,
    faces: (r.faces || []).map(f => ({
      verdict: f.verdict, fake_score: f.fake_score,
      explanation: { confidence: f.explanation && f.explanation.confidence },
      gradcam_top_regions: f.gradcam_top_regions,
    })),
  };
}

function openAgentWithResult() {
  navigate('agent');
  if (!lastDetectorResult) return;
  const verdict = lastDetectorResult.overall_verdict || 'inconclusive';
  const score = typeof lastDetectorResult.max_fake_score === 'number' ? Math.round(lastDetectorResult.max_fake_score * 100) + '%' : '';
  const title = T[currentLang].verdicts[verdict]?.title || verdict;
  const contextMsg = currentLang === 'ar'
    ? `فحصت صورة والنتيجة: ${title}${score ? ' (درجة التلاعب التقديرية: ' + score + ')' : ''}. محتاجة مساعدة.`
    : `I checked an image and the result was: ${title}${score ? ' (estimated manipulation score: ' + score + ')' : ''}. I need help.`;
  document.getElementById('chat-input').value = contextMsg;
  document.getElementById('chat-input').focus();
}

/* =====================================================
   CHAT / AGENT
   ===================================================== */

function initChat() {
  const messagesDiv = document.getElementById('chat-messages');
  if (messagesDiv.children.length === 0) {
    addMessage('assistant', T[currentLang].welcomeMsg);
  }
}

function renderRichText(el, text) {
  el.replaceChildren();
  const lines = String(text).split('\n');
  lines.forEach((line, i) => {
    line.split(/(\*\*[^*]+\*\*)/g).forEach(p => {
      if (/^\*\*[^*]+\*\*$/.test(p)) {
        const b = document.createElement('strong'); b.textContent = p.slice(2, -2); el.appendChild(b);
      } else if (p) {
        el.appendChild(document.createTextNode(p));
      }
    });
    if (i < lines.length - 1) el.appendChild(document.createElement('br'));
  });
}

function addMessage(role, text) {
  const messagesDiv = document.getElementById('chat-messages');
  const msgEl = document.createElement('div');
  msgEl.className = 'msg ' + role + (currentLang === 'en' ? ' en-msg' : '');
  renderRichText(msgEl, text);
  msgEl.setAttribute('dir', 'auto');
  messagesDiv.appendChild(msgEl);
  messagesDiv.scrollTop = messagesDiv.scrollHeight;
  return msgEl;
}

function addTypingIndicator() {
  const messagesDiv = document.getElementById('chat-messages');
  const msgEl = document.createElement('div');
  msgEl.className = 'msg assistant typing';
  msgEl.id = 'typing-indicator';
  msgEl.setAttribute('dir', 'auto');
  msgEl.innerHTML = '<div class="typing-dots"><span>•</span><span>•</span><span>•</span></div>';
  messagesDiv.appendChild(msgEl);
  messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

function removeTypingIndicator() {
  const el = document.getElementById('typing-indicator');
  if (el) el.remove();
}

function handleChatKey(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    sendMessage();
  }
}

function autoResizeTextarea(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 120) + 'px';
}

function sendQuickPhrase(lang, text) {
  const input = document.getElementById('chat-input');
  input.value = text;
  input.focus();
  sendMessage();
}

async function sendMessage() {
  if (isStreaming) return;

  const input = document.getElementById('chat-input');
  const text = input.value.trim();
  if (!text) return;

  input.value = '';
  input.style.height = 'auto';

  // Add user message
  addMessage('user', text);
  chatHistory.push({ role: 'user', content: text });

  isStreaming = true;
  document.getElementById('send-btn').disabled = true;

  addTypingIndicator();

  let assistantEl = null;
  let fullText = '';

  try {
    const res = await fetch(`${API}/api/agent/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: chatHistory.slice(-20), // last 20 messages for context
        detector_result: slimDetectorResult(lastDetectorResult),
      }),
    });

    if (!res.ok) {
      removeTypingIndicator();
      const data = await res.json().catch(() => ({}));
      addMessage('assistant', data.detail || T[currentLang].sendError);
      return;
    }

    // SSE streaming reader
    removeTypingIndicator();
    assistantEl = addMessage('assistant', '');

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop(); // keep incomplete line

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6).trim();
          if (data === '[DONE]') break;
          if (data === '') continue;
          try {
            const parsed = JSON.parse(data);
            if (parsed.delta) {
              fullText += parsed.delta;
              renderRichText(assistantEl, fullText);
              document.getElementById('chat-messages').scrollTop =
                document.getElementById('chat-messages').scrollHeight;
            } else if (parsed.consulted) {
              const src = document.createElement('div');
              src.className = 'msg-sources';
              src.textContent = (currentLang === 'ar' ? 'مصادر تمت مراجعتها: ' : 'Sources consulted: ') + parsed.consulted.slice(0, 8).join(' · ');
              assistantEl.after(src);
            } else if (parsed.error) {
              fullText += '\n⚠️ ' + parsed.error;
              renderRichText(assistantEl, fullText);
            }
          } catch {
            // Not JSON, skip
          }
        }
      }
    }

    // Handle any remaining buffer
    if (buffer.startsWith('data: ')) {
      const data = buffer.slice(6).trim();
      if (data && data !== '[DONE]') {
        try {
          const parsed = JSON.parse(data);
          if (parsed.delta) { fullText += parsed.delta; renderRichText(assistantEl, fullText); }
        } catch { /* ignore */ }
      }
    }

    if (fullText) {
      chatHistory.push({ role: 'assistant', content: fullText });
    }

  } catch (err) {
    removeTypingIndicator();
    if (assistantEl && !fullText) {
      assistantEl.textContent = T[currentLang].sendError;
    } else if (!assistantEl) {
      addMessage('assistant', T[currentLang].sendError);
    }
    console.error('Chat error:', err);
  } finally {
    isStreaming = false;
    document.getElementById('send-btn').disabled = false;
    input.focus();
  }
}

/* =====================================================
   CASES PAGE
   ===================================================== */

let casesData = null;

function toggleCaseContent() {
  const checked = document.getElementById('trigger-check').checked;
  document.getElementById('case-content').classList.toggle('shown', checked);
  if (checked && !casesData) loadCases();
}

async function loadCases() {
  if (!document.getElementById('trigger-check').checked) return;

  const category = document.getElementById('case-category-filter')?.value || '';
  const list = document.getElementById('cases-list');
  if (!list) return;

  list.innerHTML = `<div class="empty-state"><div class="empty-icon">⏳</div><p>${T[currentLang].casesLoading}</p></div>`;

  try {
    let url = `${API}/api/cases`;
    if (category) url += `?category=${encodeURIComponent(category)}`;
    const res = await fetch(url);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      list.innerHTML = `<div class="alert danger"><span class="alert-icon">❌</span><span>${escHtml(typeof err.detail === 'string' ? err.detail : 'Error loading cases')}</span></div>`;
      return;
    }
    const data = await res.json();
    casesData = data;
    renderCases(data, list);
  } catch (err) {
    list.innerHTML = `<div class="alert warn"><span class="alert-icon">⚠️</span><span>${currentLang === 'ar' ? 'خطأ في الاتصال' : 'Connection error'}</span></div>`;
    console.error('Cases error:', err);
  }
}

function renderCases(cases, list) {
  if (!cases || cases.length === 0) {
    list.innerHTML = `<div class="empty-state"><div class="empty-icon">📂</div><p>${T[currentLang].noCasesFound}</p></div>`;
    return;
  }
  const t = T[currentLang];
  list.innerHTML = '';
  cases.forEach(c => {
    const card = document.createElement('article');
    card.className = 'case-card';
    card.setAttribute('role', 'listitem');
    const tags = [c.Primary_Category, ...String(c.Secondary_Categories || '').split(';')].map(x => (x || '').trim()).filter(Boolean);
    const link = safeUrl(c.Source_URL);
    card.innerHTML = `
      <div class="case-id"><code>${escHtml(c.id || '')}</code></div>
      <h3 style="font-size:1rem; margin:.3rem 0;">${escHtml(c.Case_Title || '')}</h3>
      ${c.redaction_notice ? `<div class="redaction-notice" role="note">🔒 ${t.redactionNotice}</div>` : ''}
      <div class="case-tags" style="margin:.35rem 0;">${tags.map(tag => `<span class="tag">${escHtml(tag)}</span>`).join('')}</div>
      <p style="margin:.4rem 0 .2rem; font-size:.95rem;">${escHtml(c.Case_Summary || '')}</p>
      ${c.Lessons_Learned ? `<p style="margin:.4rem 0; font-size:.9rem;"><strong>${currentLang === 'ar' ? 'الدرس المستفاد' : 'Lesson learned'}:</strong> ${escHtml(c.Lessons_Learned)}</p>` : ''}
      <div class="case-status" title="${t.caseStatus}">${escHtml(c.Case_Type || '')}</div>
      <div class="case-source">
        ${c.Source_Name ? `${t.caseSource}: ${escHtml(c.Source_Name)}` : ''}
        ${link ? ` &bull; <a href="${escHtml(link)}" target="_blank" rel="noopener noreferrer">🔗</a>` : ''}
        ${c.Last_Verified ? ` &bull; ${t.verifiedDate}: ${escHtml(c.Last_Verified)}` : ''}
      </div>`;
    list.appendChild(card);
  });
}

/* =====================================================
   AWARENESS PAGE
   ===================================================== */

let awarenessData = null;

async function loadAwareness() {
  const category = document.getElementById('awareness-filter')?.value || '';
  const list = document.getElementById('awareness-list');
  if (!list) return;

  list.innerHTML = `<div class="empty-state"><div class="empty-icon">⏳</div><p>${T[currentLang].awarenessLoading}</p></div>`;

  try {
    let url = `${API}/api/awareness`;
    if (category) url += `?category=${encodeURIComponent(category)}`;
    const res = await fetch(url);
    if (!res.ok) {
      list.innerHTML = `<div class="alert danger"><span class="alert-icon">❌</span><span>Error loading awareness resources</span></div>`;
      return;
    }
    const data = await res.json();
    awarenessData = data;
    renderAwareness(data, list);
  } catch (err) {
    list.innerHTML = `<div class="alert warn"><span class="alert-icon">⚠️</span><span>${currentLang === 'ar' ? 'خطأ في الاتصال' : 'Connection error'}</span></div>`;
    console.error('Awareness error:', err);
  }
}

function renderAwareness(resources, list) {
  if (!resources || resources.length === 0) {
    list.innerHTML = `<div class="empty-state"><div class="empty-icon">📚</div><p>${T[currentLang].noAwarenessFound}</p></div>`;
    return;
  }
  const t = T[currentLang];
  const pref = currentLang === 'ar' ? 'Arabic' : 'English';
  const sorted = [...resources].sort((a, b) => (a.Language !== pref) - (b.Language !== pref));   // her language first
  list.innerHTML = '';
  sorted.forEach(r => {
    const card = document.createElement('article');
    card.className = 'resource-card';
    card.setAttribute('role', 'listitem');
    const link = safeUrl(r.Source_URL);
    card.innerHTML = `
      <div class="resource-id"><code>${escHtml(r.id || '')}</code>${r.Language ? ` <span class="tag">${escHtml(r.Language)}</span>` : ''}</div>
      <h3 style="font-size:1rem; margin-bottom:.4rem;">${escHtml(r.Title || '')}</h3>
      <p style="font-size:.9rem; margin:.3rem 0;">${escHtml(r.Description || '')}</p>
      ${r.Safety_Steps ? `<div style="margin-top:.6rem;"><strong style="font-size:.88rem;">${t.safetySteps}:</strong><p class="safety-steps" style="margin:.25rem 0;">${escHtml(r.Safety_Steps)}</p></div>` : ''}
      ${link ? `<div class="resource-url" style="margin-top:.4rem;">🌐 <a href="${escHtml(link)}" target="_blank" rel="noopener noreferrer">${escHtml(r.Source_Name || link)}</a></div>` : ''}
      ${r.Primary_Category ? `<div style="margin-top:.6rem;"><span class="tag">${escHtml(r.Primary_Category)}</span></div>` : ''}`;
    list.appendChild(card);
  });
}

/* =====================================================
   SUPPORT PAGE
   ===================================================== */

async function loadSupport() {
  const list = document.getElementById('support-list');
  if (!list) return;
  if (list.dataset.loaded) return;

  list.innerHTML = `<div class="empty-state"><div class="empty-icon">⏳</div><p>${T[currentLang].supportLoading}</p></div>`;

  try {
    const res = await fetch(`${API}/api/support`);
    if (!res.ok) {
      list.innerHTML = `<div class="alert danger"><span class="alert-icon">❌</span><span>Error loading support directory</span></div>`;
      return;
    }
    const data = await res.json();
    renderSupport(data, list);
    list.dataset.loaded = '1';
  } catch (err) {
    list.innerHTML = `<div class="alert warn"><span class="alert-icon">⚠️</span><span>${currentLang === 'ar' ? 'خطأ في الاتصال' : 'Connection error'}</span></div>`;
    console.error('Support error:', err);
  }
}

function renderSupport(orgs, list) {
  if (!orgs || orgs.length === 0) {
    list.innerHTML = `<div class="empty-state"><div class="empty-icon">📞</div><p>${T[currentLang].noSupportFound}</p></div>`;
    return;
  }
  const t = T[currentLang];
  list.innerHTML = '';
  orgs.forEach(org => {
    const card = document.createElement('article');
    card.className = 'support-card';
    card.setAttribute('role', 'listitem');
    const site = safeUrl(org.Website_URL);
    card.innerHTML = `
      <div class="support-name">${escHtml(org.Organization_Name || '')}</div>
      <div style="font-size:.88rem; color:var(--text-muted); margin-bottom:.4rem;">${escHtml(org.Description || '')}</div>
      <div class="contact-info">
        ${org.Contact_Info ? `<div class="contact-row"><span class="contact-icon">📞</span><span dir="ltr" style="unicode-bidi:plaintext;">${escHtml(org.Contact_Info)}</span></div>` : ''}
        ${site ? `<div class="contact-row"><span class="contact-icon">🌐</span><a href="${escHtml(site)}" target="_blank" rel="noopener noreferrer">${escHtml(site)}</a></div>` : ''}
      </div>
      ${org.Support_Type ? `<div class="service-tags"><span class="tag">${escHtml(org.Support_Type)}</span></div>` : ''}
      ${org.Last_Verified ? `<div class="verified-date">✅ ${t.verifiedDate}: ${escHtml(org.Last_Verified)}</div>` : ''}
      <div style="margin-top:.4rem; font-size:.75rem; color:var(--text-dim);"><code>${escHtml(org.id || '')}</code></div>`;
    list.appendChild(card);
  });
}

/* =====================================================
   UTILITIES
   ===================================================== */

function safeUrl(u) {
  try {
    const url = new URL(String(u));
    return (url.protocol === 'https:' || url.protocol === 'http:') ? url.href : '';
  } catch { return ''; }
}

function escHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

/* =====================================================
   INIT
   ===================================================== */

const ACTIONS = {
  navigate: (arg) => navigate(arg),
  quickExit: () => quickExit(),
  toggleLang: () => toggleLang(),
  sendMessage: () => sendMessage(),
  quickPhrase: (arg) => sendQuickPhrase('', arg),
  openAgentWithResult: () => openAgentWithResult(),
  clearUpload: () => clearUpload(),
  analyzeImage: () => analyzeImage(),
};

function bindEvents() {
  // one delegated listener for every [data-action] (inline onclick is blocked by our CSP)
  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-action]');
    if (el && ACTIONS[el.dataset.action]) ACTIONS[el.dataset.action](el.dataset.arg);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    const el = e.target.closest('[data-action][tabindex]');   // keyboard access for card-style controls
    if (el && ACTIONS[el.dataset.action]) { e.preventDefault(); ACTIONS[el.dataset.action](el.dataset.arg); }
  });
  const on = (id, ev, fn) => { const el = document.getElementById(id); if (el) el.addEventListener(ev, fn); };
  on('file-input', 'change', handleFileSelect);
  on('drop-zone', 'dragover', handleDragOver);
  on('drop-zone', 'dragleave', handleDragLeave);
  on('drop-zone', 'drop', handleDrop);
  on('drop-zone', 'keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); document.getElementById('file-input').click(); }
  });
  on('consent-check', 'change', updateAnalyzeBtn);
  on('trigger-check', 'change', toggleCaseContent);
  on('case-category-filter', 'change', loadCases);
  on('awareness-filter', 'change', loadAwareness);
  on('chat-input', 'keydown', handleChatKey);
  on('chat-input', 'input', (e) => autoResizeTextarea(e.target));
}

document.addEventListener('DOMContentLoaded', () => {
  bindEvents();

  // Apply default language
  applyLang();

  // Load categories for dropdowns
  loadCategories();

  // Init chat with welcome message
  initChat();

  // Start on home page
  navigate('home');

  // Backend health check (silent)
  fetch(`${API}/health`)
    .then(r => r.json())
    .then(data => {
      if (!data.engine_ready) {
        console.warn('Recommendation engine not ready');
      }
      if (!data.predictor_ready) {
        console.warn('Deepfake predictor not ready — detector will be limited');
      }
    })
    .catch(() => {
      console.warn('Backend not reachable — running in static mode');
    });
});
