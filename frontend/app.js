/* Mivani - clinic receptionist.
 *
 * Design rules that everything below follows:
 *   - One delegated click handler and one delegated input handler. Screens can be
 *     re-painted at any moment without ever losing a button's behaviour.
 *   - The patient hears a question, speaks once, and the app moves on. No forms.
 *   - The doctor's microphone has no recording limit. Tap to start, tap to stop.
 *   - The doctor's words become a report, the doctor confirms it, and only then
 *     does the patient hear an explanation in their own language.
 */
(function () {
  "use strict";

  var root = document.getElementById("app");
  var LANGS = window.LANGS;
  var STR = window.STR;
  var Icons = window.Icons;
  var Voice = window.Voice;

  var QUESTION_KEYS = ["name", "age", "gender", "problem", "duration"];
  var SAMPLE = "Paracetamol five hundred milligrams three times a day after breakfast, lunch " +
    "and dinner for three days. Drink plenty of fluids. Come back if the fever continues.";

  /* Extra patient-facing messages, so nothing the patient sees is ever in English.
     (Same caveat as i18n.js: a native speaker should review these.) */
  var EXTRA = {
    te: {
      generic: "ఏదో తప్పు జరిగింది. దయచేసి మళ్ళీ ప్రయత్నించండి.",
      micBlocked: "మైక్రోఫోన్ అనుమతి లేదు. బ్రౌజర్‌లో మైక్రోఫోన్‌ను అనుమతించి మళ్ళీ నొక్కండి, లేదా టైప్ చేయండి.",
      noMic: "మైక్రోఫోన్ కనిపించలేదు. దయచేసి టైప్ చేయండి.",
      typeFirst: "దయచేసి ముందు సమాధానం టైప్ చేయండి."
    },
    ta: {
      generic: "ஏதோ தவறு நடந்தது. தயவுசெய்து மீண்டும் முயலுங்கள்.",
      micBlocked: "மைக்ரோஃபோன் அனுமதி இல்லை. உலாவியில் மைக்ரோஃபோனை அனுமதித்து மீண்டும் அழுத்துங்கள், அல்லது தட்டச்சு செய்யுங்கள்.",
      noMic: "மைக்ரோஃபோன் கிடைக்கவில்லை. தயவுசெய்து தட்டச்சு செய்யுங்கள்.",
      typeFirst: "முதலில் பதிலைத் தட்டச்சு செய்யுங்கள்."
    },
    or: {
      generic: "କିଛି ଭୁଲ ହୋଇଗଲା। ଦୟାକରି ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।",
      micBlocked: "ମାଇକ୍ରୋଫୋନ୍ ଅନୁମତି ନାହିଁ। ବ୍ରାଉଜରରେ ମାଇକ୍ରୋଫୋନ୍ ଅନୁମତି ଦେଇ ପୁଣି ଦବାନ୍ତୁ, କିମ୍ବା ଟାଇପ୍ କରନ୍ତୁ।",
      noMic: "ମାଇକ୍ରୋଫୋନ୍ ମିଳିଲା ନାହିଁ। ଦୟାକରି ଟାଇପ୍ କରନ୍ତୁ।",
      typeFirst: "ଦୟାକରି ପ୍ରଥମେ ଉତ୍ତର ଟାଇପ୍ କରନ୍ତୁ।"
    },
    mr: {
      generic: "काहीतरी चुकले. कृपया पुन्हा प्रयत्न करा.",
      micBlocked: "मायक्रोफोनला परवानगी नाही. ब्राउझरमध्ये मायक्रोफोनला परवानगी देऊन पुन्हा दाबा, किंवा टाइप करा.",
      noMic: "मायक्रोफोन सापडला नाही. कृपया टाइप करा.",
      typeFirst: "कृपया आधी उत्तर टाइप करा."
    },
    ml: {
      generic: "എന്തോ കുഴപ്പം സംഭവിച്ചു. ദയവായി വീണ്ടും ശ്രമിക്കൂ.",
      micBlocked: "മൈക്രോഫോൺ അനുമതി ഇല്ല. ബ്രൗസറിൽ മൈക്രോഫോൺ അനുവദിച്ച് വീണ്ടും അമർത്തൂ, അല്ലെങ്കിൽ ടൈപ്പ് ചെയ്യൂ.",
      noMic: "മൈക്രോഫോൺ കണ്ടെത്തിയില്ല. ദയവായി ടൈപ്പ് ചെയ്യൂ.",
      typeFirst: "ദയവായി ആദ്യം ഉത്തരം ടൈപ്പ് ചെയ്യൂ."
    },
    kn: {
      generic: "ಏನೋ ತಪ್ಪಾಯಿತು. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
      micBlocked: "ಮೈಕ್ರೋಫೋನ್ ಅನುಮತಿ ಇಲ್ಲ. ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಮೈಕ್ರೋಫೋನ್ ಅನುಮತಿಸಿ ಮತ್ತೆ ಒತ್ತಿ, ಅಥವಾ ಟೈಪ್ ಮಾಡಿ.",
      noMic: "ಮೈಕ್ರೋಫೋನ್ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಟೈಪ್ ಮಾಡಿ.",
      typeFirst: "ದಯವಿಟ್ಟು ಮೊದಲು ಉತ್ತರ ಟೈಪ್ ಮಾಡಿ."
    }
  };

  var S = {
    screen: "home",
    discardRec: false,
    adviceSpoken: true,
    patientScreenBeforeDoctor: "home",
    lang: null,
    sid: null,
    index: 0,
    steps: QUESTION_KEYS.slice(),
    lastHeard: "",
    rec: null,
    recKind: null,
    recTimer: null,
    elapsed: 0,
    busy: false,
    intakeState: "ready",     // ready | listening | thinking
    intakeNote: "",
    intakeError: "",
    typeOpen: false,
    typeText: "",
    health: null,
    waitStarted: 0,
    poll: null,
    advice: null,
    speakToken: { cancelled: false },
    doc: {
      sid: null,
      patient: null,
      queue: [],
      draft: null,
      transcript: "",
      state: "idle",          // idle | starting | recording | transcribing | analysing | error
      stateAt: 0,
      elapsed: 0,
      note: "",
      error: "",
      typeOpen: false,
      typeText: "",
      showOrig: false,
      sent: false,
      sendNote: "",
      poll: null,
    },
  };

  /* ------------------------------------------------------------------ helpers */

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function t(key) {
    var dict = STR[S.lang] || STR.te;
    return dict[key] || STR.te[key] || "";
  }

  /* Patient-facing message in the patient's language (falls back to Telugu, never English). */
  function pmsg(key) {
    var d = EXTRA[S.lang] || EXTRA.te;
    return d[key] || EXTRA.te[key] || "";
  }

  function questionFor(key) {
    var dict = STR[S.lang] || STR.te;
    return (dict.q && dict.q[key]) || (STR.te.q && STR.te.q[key]) || "";
  }

  function questionEn(key) {
    return (window.EN.q && window.EN.q[key]) || "";
  }

  function langMeta() {
    return LANGS[S.lang] || {};
  }

  function api(path, opts, timeoutMs) {
    opts = opts || {};
    var ctrl = new AbortController();
    var timer = setTimeout(function () { ctrl.abort(); }, timeoutMs || 60000);
    opts.signal = ctrl.signal;
    return fetch(path, opts)
      .then(function (r) {
        return r.text().then(function (body) {
          var data = null;
          try { data = body ? JSON.parse(body) : null; } catch (e) { data = null; }
          if (!r.ok) {
            var msg = (data && (data.error || data.detail)) || ("Request failed (" + r.status + ")");
            throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
          }
          return data || {};
        });
      })
      .catch(function (err) {
        if (err && err.name === "AbortError") throw new Error("The server took too long. Please try again.");
        throw err;
      })
      .finally(function () { clearTimeout(timer); });
  }

  function toast(msg) {
    Voice.toast(msg);
  }

  function say(text) {
    if (!text) return Promise.resolve();
    return Voice.speak(text, S.lang || "te");
  }

  function stopEverything() {
    Voice.stopSpeaking();
    if (S.rec) { try { S.rec.stop(); } catch (e) {} S.rec = null; }
    clearInterval(S.recTimer); S.recTimer = null;
    S.busy = false;
  }

  function clearTimers() {
    clearInterval(S.poll); S.poll = null;
    clearInterval(S.doc.poll); S.doc.poll = null;
    clearInterval(S.recTimer); S.recTimer = null;
  }

  function mmss(ms) {
    var total = Math.floor(ms / 1000);
    var m = Math.floor(total / 60);
    var s = total % 60;
    return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
  }

  function nameOf(p) {
    if (!p) return "Unnamed patient";
    return p.name || p.name_native || "Unnamed patient";
  }

  function metaOf(p) {
    if (!p) return "";
    var bits = [];
    if (p.age) bits.push(p.age + " yrs");
    if (p.gender) bits.push(p.gender);
    if (p.duration) bits.push(p.duration);
    return bits.join(" · ");
  }

  /* ------------------------------------------------------------------- render */

  function render() {
    var html;
    try {
      switch (S.screen) {
        case "intake": html = viewIntake(); break;
        case "wait": html = viewWait(); break;
        case "advice": html = viewAdvice(); break;
        case "doctor": html = viewDoctor(); break;
        default: html = viewHome();
      }
    } catch (err) {
      /* A screen that cannot be drawn must say so, never leave the old one up:
         that is what makes a tap look like it did nothing at all. */
      console.error("Could not draw the " + S.screen + " screen:", err);
      try { toast("Something went wrong on this screen."); } catch (e) {}
      S.screen = "home";
      S.lang = null;
      S.sid = null;
      try { html = viewHome(); } catch (e) {
        html = '<main class="stage center"><p class="error-note">Something went wrong. Please reload the page.</p></main>';
      }
    }
    root.innerHTML = html;
    if (S.screen === "doctor" && S.doc.state === "recording") {
      var el = document.getElementById("dtime");
      if (el) el.textContent = mmss(S.doc.elapsed);
    }
  }

  function roleTabs(active) {
    return '' +
      '<button class="chip-btn role-tab' + (active === "patient" ? " active" : "") + '" data-act="patient-view" aria-label="Patient screen" aria-pressed="' + (active === "patient") + '">' + Icons.patient + '<span>Patient</span></button>' +
      '<button class="chip-btn role-tab' + (active === "doctor" ? " active" : "") + '" data-act="doctor" aria-label="Doctor screen" aria-pressed="' + (active === "doctor") + '">' + Icons.stethoscope + '<span>Doctor</span></button>';
  }

  function topbar(right, back) {
    return '' +
      '<header class="topbar">' +
        '<div class="topbar-left">' +
          (back ? '<button class="icon-btn" data-act="back" aria-label="Back">' + Icons.back + '</button>' : '') +
          '<span class="brand"><span class="brand-dot"></span>Mivani</span>' +
        '</div>' +
        '<div class="topbar-right">' + (right || '') + '</div>' +
      '</header>';
  }

  /* --------------------------------------------------------------------- home */

  function viewHome() {
    var cards = Object.keys(LANGS).map(function (code) {
      var meta = LANGS[code];
      return '' +
        '<button class="lang-card" data-act="lang" data-lang="' + code + '" lang="' + meta.bcp + '">' +
          '<span class="lang-native">' + esc(meta.native) + '</span>' +
          '<span class="lang-en">' + esc(meta.english) + '</span>' +
        '</button>';
    }).join("");

    var key = S.health ? (S.health.sarvam ? "" : "demo") : "";

    return '' +
      '<div class="screen home">' +
        topbar(roleTabs("patient")) +
        '<main class="home-main">' +
          '<div class="home-hero">' +
            '<p class="home-eyebrow">Clinic reception</p>' +
            '<h1 class="home-title">Mivani</h1>' +
            '<p class="home-tag">The receptionist who speaks your language.</p>' +
          '</div>' +
          '<h2 class="home-choose">Choose your language</h2>' +
          '<div class="lang-grid">' + cards + '</div>' +
          '<p class="home-foot">Mivani asks five short questions by voice. ' +
            'Your doctor then sees your answers and explains the advice in your language.</p>' +
          (key === "demo" ? '<p class="banner banner-soft">Demo mode: no Sarvam key found, so sample answers are used.</p>' : '') +
        '</main>' +
      '</div>';
  }

  /* ------------------------------------------------------------------- intake */

  function viewIntake() {
    if (!S.lang) return viewHome();
    var key = S.steps[S.index] || "name";
    var total = S.steps.length;
    var dots = "";
    for (var i = 0; i < total; i++) {
      dots += '<span class="dot' + (i < S.index ? " done" : i === S.index ? " now" : "") + '"></span>';
    }

    var micState = S.intakeState;
    var micIcon = micState === "listening" ? Icons.stop : Icons.mic;
    var hint = micState === "listening" ? t("listening")
      : micState === "thinking" ? t("processing")
      : t("tapToSpeak");

    return '' +
      '<div class="screen intake">' +
        topbar(
          '<button class="chip-btn" data-act="change">' + esc(langMeta().native || "") + '</button>' + roleTabs("patient"),
        ) +
        '<main class="stage">' +
          '<div class="progress" aria-hidden="true">' + dots + '</div>' +
          (S.lastHeard ? '<p class="heard-line">' + Icons.check + '<span>' + esc(S.lastHeard) + '</span></p>' : '') +
          '<section class="q-card">' +
            '<p class="q-en">' + esc(questionEn(key)) + '</p>' +
            '<h1 class="q-native" lang="' + esc(langMeta().bcp || "") + '">' + esc(questionFor(key)) + '</h1>' +
            '<button class="q-hear" data-act="hear">' + Icons.speaker + '<span>' + esc(t("hearAgain")) + '</span></button>' +
          '</section>' +

          '<section class="answer">' +
            '<div class="mic-wrap' + (micState === "listening" ? " live" : "") + '">' +
              '<span class="mic-ring"></span>' +
              '<button class="mic-btn" data-act="mic" aria-label="' + esc(hint) + '">' + micIcon + '</button>' +
            '</div>' +
            '<p class="mic-hint' + (micState === "listening" ? " strong" : "") + '">' + esc(hint) + '</p>' +
            (micState === "listening"
              ? '<p class="mic-time"><span id="ptime">' + mmss(S.elapsed) + '</span> · ' + esc(t("stopHint")) + '</p>' : '') +
            (S.intakeNote ? '<p class="note">' + esc(S.intakeNote) + '</p>' : '') +
            (S.intakeError ? '<p class="error-note">' + esc(S.intakeError) + '</p>' : '') +
            '<div class="answer-tools">' +
              (["name", "age", "gender"].indexOf(key) >= 0
                ? '<button class="ghost-btn" data-act="skip">' + esc(t("skip")) + '</button>' : "") +
              '<button class="ghost-btn" data-act="type">' + Icons.keyboard + '<span>' + esc(t("typeInstead")) + '</span></button>' +
            '</div>' +
            (S.typeOpen
              ? '<div class="type-box">' +
                  '<input class="type-input" id="typeInput" type="text" autocomplete="off" ' +
                    'placeholder="' + esc(questionEn(key)) + '" value="' + esc(S.typeText) + '">' +
                  '<button class="primary-btn" data-act="type-send">' + esc(t("next") || "→") + '</button>' +
                '</div>'
              : "") +
          '</section>' +
        '</main>' +
      '</div>';
  }

  /* --------------------------------------------------------------------- wait */

  function viewWait() {
    return '' +
      '<div class="screen wait">' +
        topbar('<span class="chip-btn quiet">' + esc(langMeta().native || "") + '</span>' + roleTabs("patient")) +
        '<main class="stage center">' +
          '<div class="wait-orb"><span></span><span></span><span></span></div>' +
          '<h1 class="wait-title">' + esc(t("waitTitle")) + '</h1>' +
          '<p class="wait-sub">' + esc(t("waitSub")) + '</p>' +
          '<p class="wait-note">' + esc(window.EN.waitTitle) + '</p>' +
          '<button class="ghost-btn" data-act="hear-wait">' + Icons.speaker + '<span>' + esc(t("hearAgain")) + '</span></button>' +
          '<button class="link-btn quiet-link" data-act="new">' + esc(t("newPatient")) + '</button>' +
        '</main>' +
      '</div>';
  }

  /* ------------------------------------------------------------------- advice */

  function viewAdvice() {
    var a = S.advice;
    if (!a) {
      return '<div class="screen"><main class="stage center"><p>' + esc(t("processing")) + '</p></main></div>';
    }
    var lang = S.lang;
    var explain = a.explanation || "";
    var explainUntranslated = lang !== "en" && explain && a.explanation_en && explain === a.explanation_en;

    var adviceRows = (a.advice || []).map(function (line) {
      var untranslated = lang !== "en" && line.text === line.en;
      return '<li class="advice-li' + (untranslated ? " en-only" : "") + '">' +
        '<span class="tick">' + Icons.check + '</span>' +
        '<span lang="' + esc(langMeta().bcp || "") + '">' + esc(line.text) + '</span>' +
        (untranslated ? '<em class="mini">English</em>' : '') + '</li>';
    }).join("");

    var meds = (a.medicines || []).map(function (m) {
      var untranslated = lang !== "en" && m.when && m.when_en && m.when === m.when_en;
      return '' +
        '<tr>' +
          '<td data-label="' + esc(t("th")[0]) + '"><strong>' + esc(m.name) + '</strong>' +
            (m.dose ? '<span class="dose">' + esc(m.dose) + '</span>' : '') + '</td>' +
          '<td data-label="' + esc(t("th")[1]) + '">' + esc(m.times_per_day || "—") + '</td>' +
          '<td data-label="' + esc(t("th")[2]) + '">' + esc(m.when || "—") +
            (untranslated ? '<em class="mini">English</em>' : '') + '</td>' +
          '<td data-label="' + esc(t("th")[3]) + '">' + esc(m.days || "—") + '</td>' +
        '</tr>';
    }).join("");

    return '' +
      '<div class="screen advice">' +
        topbar('<span class="chip-btn quiet">' + esc(langMeta().native || "") + '</span>' + roleTabs("patient")) +
        '<main class="advice-main">' +
          '<p class="advice-kicker">' + Icons.file + '<span>' + esc(t("adviceTitle")) + '</span></p>' +
          (a.patient_name ? '<p class="advice-name">' + esc(a.patient_name) + '</p>' : '') +

          (explain
            ? '<section class="advice-explain">' +
                '<h2>' + esc(t("explainTitle")) + '</h2>' +
                '<p lang="' + esc(langMeta().bcp || "") + '" class="' + (explainUntranslated ? "en-only" : "") + '">' +
                  esc(explain) + '</p>' +
              '</section>' : "") +

          (adviceRows
            ? '<section class="advice-block"><h3>' + esc(t("adviceTitle")) + '</h3><ul>' + adviceRows + '</ul></section>'
            : "") +

          (meds
            ? '<section class="advice-block">' +
                '<h3>' + esc(t("medicineTitle")) + '</h3>' +
                '<table class="med-table">' +
                  '<thead><tr>' + t("th").map(function (h) { return '<th>' + esc(h) + '</th>'; }).join("") + '</tr></thead>' +
                  '<tbody>' + meds + '</tbody>' +
                '</table>' +
              '</section>' : "") +

          (a.follow_up
            ? '<section class="advice-block follow"><h3>' + esc(t("followUpTitle") || "Follow-up") + '</h3>' +
                '<p lang="' + esc(langMeta().bcp || "") + '" class="' +
                (lang !== "en" && a.follow_up === a.follow_up_en ? "en-only" : "") + '">' +
                esc(a.follow_up) + '</p></section>' : "") +

          (!a.fully_translated
            ? '<p class="banner banner-warn">Some lines could not be translated and are shown in English. ' +
              'Please ask the front desk for help.</p>' : "") +

          '<div class="advice-actions">' +
            '<button class="primary-btn" data-act="advice-hear">' + Icons.speaker + '<span>' + esc(t("listenAgain")) + '</span></button>' +
            '<button class="ghost-btn" data-act="new">' + esc(t("newPatient")) + '</button>' +
          '</div>' +
        '</main>' +
      '</div>';
  }

  /* ------------------------------------------------------------------- doctor */

  function viewDoctor() {
    var d = S.doc;
    var q = d.queue || [];
    var queueHtml = q.length ? q.map(function (item) {
      var active = item.id === d.sid ? " active" : "";
      return '' +
        '<button class="queue-item' + active + '" data-act="open" data-sid="' + esc(item.id) + '">' +
          '<span class="qi-name">' + esc(item.name || item.name_native || "Unnamed patient") + '</span>' +
          '<span class="qi-meta">' + esc([item.age ? item.age + " yrs" : "", item.gender].filter(Boolean).join(" · ")) + '</span>' +
          '<span class="qi-problem">' + esc(item.problem || "No problem recorded") + '</span>' +
          '<span class="qi-foot"><span class="qi-lang">' + esc(item.language_name || "") + '</span>' +
            '<span class="qi-time">' + (item.created ? new Date(item.created * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "") + '</span>' +
          '</span>' +
        '</button>';
    }).join("") : '<p class="queue-empty">No patients waiting. Keep this screen open.</p>';

    var p = d.patient;
    var patientCard = p ? patientHtml(p) : '<div class="panel-empty">Select a patient from the queue.</div>';

    return '' +
      '<div class="screen doctor">' +
        topbar(
          '<button class="chip-btn" data-act="refresh">' + Icons.refresh + '<span>Refresh</span></button>' +
          roleTabs("doctor"),
          true
        ) +
        '<main class="doc-main">' +
          '<aside class="queue">' +
            '<div class="queue-head"><h2>Waiting room</h2><span class="count">' + q.length + '</span></div>' +
            queueHtml +
            (S.health && !S.health.sarvam
              ? '<p class="banner banner-soft">No Sarvam key: sample data is used.</p>' : "") +
          '</aside>' +
          '<section class="consult">' +
            patientCard +
            (p ? consultHtml(d) : "") +
          '</section>' +
        '</main>' +
      '</div>';
  }

  function patientHtml(p) {
    var prof = p.profile || {};
    var rows = [
      ["Name", prof.name || prof.name_native || "—"],
      ["Age", prof.age || "—"],
      ["Gender", prof.gender || "—"],
      ["Problem", prof.problem || "—"],
      ["Duration", prof.duration || "—"],
      ["Spoke", p.language_name || ""],
    ].map(function (r) {
      var val = r[0] === "Problem" ? '<strong>' + esc(r[1]) + '</strong>' : esc(r[1]);
      return '<div class="kv"><dt>' + esc(r[0]) + '</dt><dd>' + val + '</dd></div>';
    }).join("");

    var orig = "";
    if (S.doc.showOrig && (p.originals || []).length) {
      orig = '<div class="originals">' + (p.originals || []).map(function (o) {
        return '<div class="orig-row"><span class="orig-q">' + esc(o.question_en) + '</span>' +
          '<span class="orig-native">' + esc(o.native || "—") + '</span>' +
          '<span class="orig-en">' + esc(o.english || "") + '</span></div>';
      }).join("") + '</div>';
    }

    return '' +
      '<article class="patient-card">' +
        '<div class="pc-head">' +
          '<div>' +
            '<h2>' + esc(nameOf(p)) + '</h2>' +
            '<p class="pc-meta">' + esc(metaOf(p)) + '</p>' +
          '</div>' +
          '<span class="pill">' + esc(p.language_name || "") + '</span>' +
        '</div>' +
        '<dl class="kv-list">' + rows + '</dl>' +
        '<button class="link-btn" data-act="orig">' +
          (S.doc.showOrig ? "Hide the patient's own words" : "Show the patient's own words") + '</button>' +
        orig +
        (p.demo ? '<p class="banner banner-soft">Sample patient (demo mode).</p>' : "") +
      '</article>';
  }

  function consultHtml(d) {
    if (d.sent) {
      return '' +
        '<article class="panel sent-panel">' +
          '<div class="sent-badge">' + Icons.check + '</div>' +
          '<h2>Report sent to the patient</h2>' +
          '<p>The advice is now on the patient screen, written and spoken in ' +
            esc((d.patient && d.patient.language_name) || "their language") + '.</p>' +
          (d.sendNote ? '<p class="banner banner-warn">' + esc(d.sendNote) + '</p>' : "") +
          '<div class="report-actions">' +
            '<button class="primary-btn" data-act="next">Next patient</button>' +
            '<button class="ghost-btn" data-act="reedit">Edit this report</button>' +
          '</div>' +
        '</article>';
    }

    if (d.draft) return reportHtml(d);

    var recording = d.state === "recording";
    var busy = d.state === "starting" || d.state === "transcribing" || d.state === "analysing";
    var label = d.state === "starting" ? "Opening the microphone…"
      : d.state === "transcribing" ? "Turning your words into text…"
      : d.state === "analysing" ? "Analysing what you said and writing the report…"
      : recording ? "Recording. Tap to stop."
      : "Tap the mic and tell me about this patient.";

    var icon = recording ? Icons.stop : Icons.mic;

    return '' +
      '<article class="panel consult-panel">' +
        '<div class="mic-row">' +
          '<div class="mic-wrap big' + (recording ? " live" : "") + '">' +
            '<span class="mic-ring"></span>' +
            '<button class="mic-btn' + (busy ? " busy" : "") + '" data-act="dmic" aria-label="Record">' + icon + '</button>' +
          '</div>' +
          '<div class="mic-copy">' +
            '<p class="mic-hint strong">' + esc(label) + '</p>' +
            (recording
              ? '<p class="mic-time"><span id="dtime">' + mmss(d.elapsed) + '</span> · tap the mic to stop</p>'
              : '<p class="mic-sub">No time limit. Speak as long as you need: medicines, doses, ' +
                'what to avoid, when to come back.</p>') +
            (d.state === "analysing" ? '<p class="note shimmer">Reading the consultation…</p>' : "") +
          '</div>' +
        '</div>' +

        (d.error ? '<p class="error-note">' + esc(d.error) + '</p>' : "") +
        (d.note ? '<p class="banner banner-warn">' + esc(d.note) + '</p>' : "") +

        '<div class="consult-tools">' +
          '<button class="ghost-btn" data-act="dtype">' + Icons.keyboard + '<span>' +
            (d.typeOpen ? "Hide typing" : "Type instead") + '</span></button>' +
          '<button class="ghost-btn" data-act="dsample">' + Icons.sparkle + '<span>Use a sample consultation</span></button>' +
        '</div>' +

        (d.typeOpen
          ? '<div class="type-box big">' +
              '<textarea class="type-input" id="docType" rows="4" placeholder="e.g. Paracetamol 500 mg three times a day for three days. Drink fluids. Come back if fever persists.">' +
                esc(d.typeText) + '</textarea>' +
              '<button class="primary-btn" data-act="dtext-send">Create report</button>' +
            '</div>' : "") +
      '</article>';
  }

  function reportHtml(d) {
    var r = d.draft;
    var advice = (r.advice || []).map(function (line, i) {
      return '' +
        '<div class="edit-row">' +
          '<input class="edit-input" data-list="advice" data-i="' + i + '" value="' + esc(line) + '" ' +
            'placeholder="Advice line">' +
          '<button class="icon-btn danger" data-act="del-advice" data-i="' + i + '" aria-label="Remove">' + Icons.trash + '</button>' +
        '</div>';
    }).join("");

    var meds = (r.medicines || []).map(function (m, i) {
      return '' +
        '<div class="med-edit">' +
          '<div class="med-line">' +
            '<input class="edit-input" data-med="name" data-i="' + i + '" value="' + esc(m.name) + '" placeholder="Medicine">' +
            '<input class="edit-input" data-med="dose" data-i="' + i + '" value="' + esc(m.dose) + '" placeholder="Dose">' +
            '<input class="edit-input" data-med="times_per_day" data-i="' + i + '" value="' + esc(m.times_per_day) + '" placeholder="Times" title="Times per day">' +
            '<input class="edit-input" data-med="days" data-i="' + i + '" value="' + esc(m.days) + '" placeholder="Days" title="How many days">' +
            '<button class="icon-btn danger" data-act="del-med" data-i="' + i + '" aria-label="Remove">' + Icons.trash + '</button>' +
          '</div>' +
          '<input class="edit-input" data-med="when" data-i="' + i + '" value="' + esc(m.when) + '" placeholder="When, e.g. after food">' +
        '</div>';
    }).join("");

    return '' +
      '<article class="panel report">' +
        '<div class="panel-head">' +
          '<h2>' + Icons.file + '<span>Report</span></h2>' +
          '<span class="pill soft">' + esc((d.patient && d.patient.language_name) || "") + '</span>' +
        '</div>' +

        '<p class="panel-sub">Check every line. The patient hears this in their own language when you send it.</p>' +

        (d.transcript
          ? '<details class="transcript" open>' +
              '<summary>What I heard</summary>' +
              '<p>' + esc(d.transcript) + '</p>' +
            '</details>' : "") +

        (d.note ? '<p class="banner banner-warn">' + esc(d.note) + '</p>' : "") +

        '<label class="field">' +
          '<span class="field-label">Summary for the file</span>' +
          '<textarea class="edit-input" data-field="summary" rows="2">' + esc(r.summary) + '</textarea>' +
        '</label>' +

        '<div class="field">' +
          '<span class="field-label">Advice to the patient</span>' +
          (advice || '<p class="hint-line">No advice lines yet.</p>') +
          '<button class="link-btn" data-act="add-advice">' + Icons.plus + '<span>Add a line</span></button>' +
        '</div>' +

        '<div class="field">' +
          '<span class="field-label">Medicines</span>' +
          (meds || '<p class="hint-line">No medicines recorded.</p>') +
          '<button class="link-btn" data-act="add-med">' + Icons.plus + '<span>Add a medicine</span></button>' +
        '</div>' +

        '<label class="field">' +
          '<span class="field-label">Follow-up</span>' +
          '<input class="edit-input" data-field="follow_up" value="' + esc(r.follow_up) + '" placeholder="When to come back">' +
        '</label>' +

        '<label class="field">' +
          '<span class="field-label">What the patient will hear <em class="mini">in English, translated when you send</em></span>' +
          '<textarea class="edit-input" data-field="explain" rows="4">' + esc(r.explain) + '</textarea>' +
        '</label>' +

        '<div class="report-actions">' +
          '<button class="primary-btn" data-act="submit">Send to patient</button>' +
          '<button class="ghost-btn" data-act="rerecord">Record again</button>' +
        '</div>' +
      '</article>';
  }

  /* ------------------------------------------------------------------- events */

  function go(screen) {
    if (S.screen === screen) { render(); return; }
    clearTimers();
    S.screen = screen;
    S.speakToken.cancelled = true;
    S.speakToken = { cancelled: false };
    Voice.stopSpeaking();
    render();
  }

  function pickLanguage(code) {
    if (!LANGS[code]) return;

    /* State first, then the screen, and only then anything that can fail.
       Audio is a nice-to-have: a blocked AudioContext, a missing voice or a slow
       TTS lookup must never leave the patient stranded on the language screen. */
    S.lang = code;
    S.sid = null;
    S.index = 0;
    S.steps = QUESTION_KEYS.slice();
    S.lastHeard = "";
    S.intakeState = "ready";
    S.intakeNote = "";
    S.intakeError = "";
    S.typeOpen = false;
    S.typeText = "";
    S.advice = null;
    S.speakToken = { cancelled: false };
    S.screen = "intake";

    try { stopEverything(); } catch (e) { console.warn("Could not stop audio:", e); }
    try { clearTimers(); } catch (e) { console.warn("Could not clear timers:", e); }
    try { Voice.unlock(); } catch (e) { /* autoplay unlock is optional */ }

    render();

    var first = "";
    try {
      first = questionFor(S.steps[0]);
      Voice.prefetch([t("greeting"), first], code);
    } catch (e) {
      console.warn("Could not prefetch the greeting:", e);
    }

    api("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: code }),
    }, 20000).then(function (data) {
      S.sid = data.id;
      if (Array.isArray(data.steps) && data.steps.length) S.steps = data.steps;
      if (S.screen !== "intake" || S.lang !== code) return;   // the patient moved on
      render();                                               // steps may have changed
      try {
        var texts = [t("greeting")];
        S.steps.forEach(function (k) { texts.push(questionFor(k)); });
        Voice.prefetch(texts, code);
        renderQuestionAudio();
        var token = S.speakToken;
        Voice.speak(t("greeting"), code).then(function () {
          if (token.cancelled) return;
          return Voice.speak(questionFor(S.steps[S.index]), code);
        });
      } catch (e) {
        console.warn("Could not speak the first question:", e);
      }
    }).catch(function (err) {
      console.warn("Could not start the session:", err);
      S.intakeError = pmsg("generic");
      render();
    });
  }

  function renderQuestionAudio() {
    var key = S.steps[S.index];
    if (!key) return;
    // Prefetch neighbours so the next question starts instantly.
    Voice.prefetch([questionFor(key)], S.lang);
  }

  function hearQuestion() {
    if (!S.lang) return;
    Voice.stopSpeaking();
    var token = S.speakToken;
    Voice.speak(questionFor(S.steps[S.index]), S.lang).then(function () {
      if (token.cancelled) return;
    });
  }

  function startPatientMic() {
    if (!S.sid || S.busy) return;
    if (S.intakeState === "listening") {
      if (!S.rec) { S.intakeState = "ready"; render(); return; }
      stopPatientMic();
      return;
    }
    Voice.stopSpeaking();
    S.intakeError = "";
    S.intakeNote = "";
    S.intakeState = "listening";
    S.elapsed = 0;
    render();

    Voice.start({
      autoStop: true,
      silenceMs: 1500,
      maxMs: 15000,
      onTick: function (ms) {
        S.elapsed = ms;
        var el = document.getElementById("ptime");
        if (el) el.textContent = mmss(ms);
      },
    }).then(function (handle) {
      S.rec = handle;
      S.recKind = "patient";
      handle.promise.then(function (res) {
        S.rec = null;
        sendPatientAudio(res);
      }).catch(function (err) {
        S.rec = null;
        S.intakeState = "ready";
        S.intakeError = micProblem(err, true);
        render();
      });
    }).catch(function (err) {
      S.intakeState = "ready";
      S.intakeError = micProblem(err, true);
      render();
    });
  }

  function stopPatientMic() {
    if (S.rec) {
      S.intakeState = "thinking";
      render();
      S.rec.stop();
    }
  }

  function micProblem(err, forPatient) {
    var name = (err && err.name) || "";
    var blocked = name === "NotAllowedError" || name === "SecurityError";
    var missing = name === "NotFoundError" || name === "DevicesNotFoundError";
    if (forPatient) {
      if (err) console.warn("Microphone problem:", err);
      return blocked ? pmsg("micBlocked") : missing ? pmsg("noMic") : pmsg("generic");
    }
    if (blocked) {
      return "Microphone access is blocked. Allow the microphone in the browser and tap again, or type the answer.";
    }
    if (missing) {
      return "No microphone was found. Type the answer instead.";
    }
    return (err && err.message) || "The microphone did not start. Please try again.";
  }

  function sendPatientAudio(res) {
    if (S.discardRec) {            // the user switched to the Doctor tab mid-recording
      S.discardRec = false;
      S.intakeState = "ready";
      render();
      return;
    }
    var blob = (res && (res.wav || res.raw)) || null;
    if (!blob || blob.size < 1200) {
      S.intakeState = "ready";
      S.intakeNote = t("retry");
      render();
      say(t("retry"));
      return;
    }
    S.intakeState = "thinking";
    render();

    var fd = new FormData();
    fd.append("index", String(S.index));
    fd.append("audio", blob, "answer.wav");

    api("/api/session/" + S.sid + "/answer", { method: "POST", body: fd }, 90000)
      .then(function (data) {
        if (!data.ok) {
          S.intakeState = "ready";
          if (data.retry) {
            // Always the patient's own language, never the server's English text.
            S.intakeNote = t("retry");
            if (S.screen === "intake") say(S.intakeNote);
          } else {
            console.warn("Answer failed:", data.error);
            S.intakeError = pmsg("generic");
          }
          render();
          return;
        }
        acceptAnswer(data);
      })
      .catch(function (err) {
        console.warn("Answer request failed:", err);
        S.intakeState = "ready";
        S.intakeError = pmsg("generic");
        render();
      });
  }

  function acceptAnswer(data) {
    S.lastHeard = data.transcript || data.value || "";
    S.intakeState = "ready";
    S.intakeNote = "";
    S.intakeError = "";

    if (data.done || S.index >= S.steps.length - 1) {
      finishIntake();
      return;
    }
    S.index += 1;
    S.typeOpen = false;
    S.typeText = "";
    render();
    renderQuestionAudio();
    if (S.screen !== "intake") return;
    var token = S.speakToken;
    Voice.speak(questionFor(S.steps[S.index]), S.lang).then(function () {
      if (token.cancelled) return;
    });
  }

  function sendTypedAnswer() {
    var input = document.getElementById("typeInput");
    var text = (input ? input.value : S.typeText || "").trim();
    if (!text) { S.intakeError = pmsg("typeFirst"); render(); return; }
    S.intakeState = "thinking";
    render();
    api("/api/session/" + S.sid + "/answer-text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ index: S.index, text: text }),
    }, 60000).then(function (data) {
      acceptAnswer(data);
    }).catch(function (err) {
      console.warn("Typed answer failed:", err);
      S.intakeState = "ready";
      S.intakeError = pmsg("generic");
      render();
    });
  }

  function skipQuestion() {
    if (!S.sid) return;
    api("/api/session/" + S.sid + "/skip", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ index: S.index }),
    }, 15000).then(function (data) {
      S.lastHeard = "";
      if (S.index >= S.steps.length - 1) { finishIntake(); return; }
      S.index = Math.max(S.index + 1, data.step || S.index + 1);
      render();
      if (S.screen === "intake") Voice.speak(questionFor(S.steps[S.index]), S.lang);
    }).catch(function (err) {
      console.warn("Skip failed:", err);
      S.intakeError = pmsg("generic");
      render();
    });
  }

  function finishIntake() {
    S.intakeState = "ready";
    var onDoctor = S.screen === "doctor";
    if (onDoctor) S.patientScreenBeforeDoctor = "wait";   // doctor tab stays put
    else S.screen = "wait";
    S.waitStarted = Date.now();
    render();
    if (!onDoctor) Voice.speak(t("waitTitle"), S.lang);

    api("/api/session/" + S.sid + "/finish", { method: "POST" }, 60000)
      .catch(function (err) {
        // Even if polishing failed, the session is usually still waiting.
        console.warn(err);
      })
      .then(function () {
        startWaiting();
      });
  }

  function startWaiting() {
    clearInterval(S.poll);
    var check = function () {
      api("/api/session/" + S.sid, {}, 15000).then(function (data) {
        if (data.status === "submitted" && data.advice) {
          clearInterval(S.poll);
          S.poll = null;
          showAdvice(data.advice);
        }
      }).catch(function () { /* keep waiting quietly */ });
    };
    check();
    S.poll = setInterval(check, 3000);
  }

  function adviceLines(advice) {
    var lines = [];
    if (advice.explanation) lines.push(advice.explanation);
    (advice.advice || []).forEach(function (a) { if (a.text) lines.push(a.text); });
    if (advice.follow_up) lines.push(advice.follow_up);
    return lines;
  }

  function showAdvice(advice) {
    S.advice = advice;
    var lines = adviceLines(advice);
    Voice.prefetch(lines, S.lang);
    if (S.screen === "doctor") {
      // The doctor tab is open: keep it, and play the advice when the Patient tab is opened.
      S.patientScreenBeforeDoctor = "advice";
      S.adviceSpoken = false;
      return;
    }
    S.screen = "advice";
    S.adviceSpoken = true;
    S.speakToken = { cancelled: false };
    render();
    Voice.speakAll(lines, S.lang, S.speakToken);
  }

  /* -------------------------------------------------------------- doctor logic */

  function enterDoctor() {
    if (S.screen !== "doctor") S.patientScreenBeforeDoctor = S.screen;
    // Keep the patient's "waiting for advice" poll alive; only the doctor poll is restarted.
    clearInterval(S.doc.poll); S.doc.poll = null;
    Voice.stopSpeaking();
    if (S.rec && S.recKind !== "doctor") {          // a patient answer was being recorded
      S.discardRec = true;
      try { S.rec.stop(); } catch (e) {}
      S.rec = null;
    }
    clearInterval(S.recTimer); S.recTimer = null;
    S.busy = false;
    if (S.intakeState !== "ready") S.intakeState = "ready";
    S.screen = "doctor";
    render();
    loadQueue(true);
    S.doc.poll = setInterval(function () { loadQueue(false); }, 5000);
  }

  function doctorIsBusy() {
    var d = S.doc;
    return !!(d.draft || d.typeOpen || d.state !== "idle");
  }

  function loadQueue(justEntered) {
    return api("/api/doctor/queue", {}, 15000).then(function (data) {
      var d = S.doc;
      d.queue = data.queue || [];
      var ids = d.queue.map(function (item) { return item.id; });
      var inQueue = d.sid && ids.indexOf(d.sid) >= 0;

      if (S.screen === "doctor") {
        // The patient who has just finished on this device is opened for the doctor straight away.
        var justFinished = justEntered && S.sid && ids.indexOf(S.sid) >= 0 && S.sid !== d.sid;
        if (justFinished && (d.sent || !doctorIsBusy())) { openPatient(S.sid); return; }
        if (!d.sid && d.queue.length) { openPatient(d.queue[0].id); return; }
        if (d.sid && !inQueue && !d.sent && d.patient && d.patient.status !== "submitted") {
          // The open patient left the queue: move on to the next one.
          d.sid = null; d.patient = null; d.draft = null;
          if (d.queue.length) { openPatient(d.queue[0].id); return; }
        }
        // Never repaint while the doctor is typing or dictating: it would steal the caret.
        if (d.sent || (!d.draft && d.state === "idle" && !d.typeOpen)) render();
      }
    }).catch(function () { /* offline: keep the last queue */ });
  }

  function openPatient(sid) {
    if (!sid) return;
    if (S.rec) { try { S.rec.stop(); } catch (e) {} S.rec = null; }
    S.doc.sid = sid;
    S.doc.sent = false;
    S.doc.sendNote = "";
    S.doc.error = "";
    S.doc.note = "";
    S.doc.transcript = "";
    S.doc.draft = null;
    S.doc.typeOpen = false;
    S.doc.typeText = "";
    S.doc.showOrig = false;
    S.doc.state = "idle";
    render();
    api("/api/doctor/session/" + sid, {}, 20000).then(function (p) {
      if (S.doc.sid !== sid) return;
      S.doc.patient = p;
      S.doc.draft = p.draft || null;
      S.doc.transcript = p.transcript || "";
      S.doc.state = "idle";
      render();
    }).catch(function (err) {
      S.doc.error = err.message;
      render();
    });
  }

  function setDocState(state) {
    S.doc.state = state;
    S.doc.stateAt = Date.now();
  }

  function toggleDoctorMic() {
    var d = S.doc;
    var now = Date.now();
    if (!d.sid) return;
    // One tap must never be read as "start then instantly stop".
    if (now - d.stateAt < 500) return;
    if (d.state === "starting" || d.state === "transcribing" || d.state === "analysing") return;
    if (d.state === "recording") { stopDoctorRecording(); return; }
    startDoctorRecording();
  }

  function startDoctorRecording() {
    var d = S.doc;
    Voice.stopSpeaking();
    d.error = "";
    d.note = "";
    d.elapsed = 0;
    setDocState("starting");
    render();

    Voice.start({
      autoStop: false,          // <-- no silence timer: the doctor decides
      onTick: function (ms) {
        d.elapsed = ms;
        var el = document.getElementById("dtime");
        if (el) el.textContent = mmss(ms);
      },
    }).then(function (handle) {
      if (S.screen !== "doctor" || S.doc.state !== "starting") {
        handle.stop();
        return;
      }
      S.rec = handle;
      S.recKind = "doctor";
      setDocState("recording");
      render();
      handle.promise.then(function (res) {
        S.rec = null;
        handleDoctorAudio(res);
      }).catch(function (err) {
        S.rec = null;
        setDocState("idle");
        d.error = micProblem(err);
        render();
      });
    }).catch(function (err) {
      setDocState("idle");
      d.error = micProblem(err);
      render();
    });
  }

  function stopDoctorRecording() {
    if (!S.rec) { setDocState("idle"); render(); return; }
    setDocState("transcribing");
    render();
    try { S.rec.stop(); } catch (e) { setDocState("idle"); render(); }
  }

  async function handleDoctorAudio(res) {
    var d = S.doc;
    var blob = (res && (res.wav || res.raw)) || null;
    if (!blob || blob.size < 1200 || (res && res.ms < 600)) {
      setDocState("idle");
      d.error = "That recording was too short. Tap the mic and speak again.";
      render();
      return;
    }
    setDocState("transcribing");
    render();

    try {
      var chunks = await wavChunks(blob, 24);
      var texts = await transcribeChunks(chunks);
      var joined = texts.join(" ").replace(/\s+/g, " ").trim();
      if (!joined) {
        setDocState("error");
        d.error = "No speech was recognised. Try again, a little closer to the microphone, or use the sample consultation.";
        render();
        return;
      }
      setDocState("analysing");
      d.transcript = joined;
      render();
      var data = await api("/api/session/" + d.sid + "/doctor-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: joined }),
      }, 60000);
      if (!data.ok) throw new Error(data.error || "The report could not be created.");
      d.draft = data.draft;
      d.transcript = data.transcript || joined;
      d.note = data.note || "";
      setDocState("idle");
      render();
    } catch (err) {
      setDocState("error");
      d.error = err.message;
      render();
    }
  }

  function transcribeChunks(chunks) {
    var results = new Array(chunks.length).fill("");
    var failures = [];
    var queue = chunks.map(function (c, i) { return i; });
    var workers = [];
    var limit = Math.min(3, chunks.length);

    function next() {
      if (!queue.length) return Promise.resolve();
      var i = queue.shift();
      var fd = new FormData();
      fd.append("audio", chunks[i], "part" + i + ".wav");
      return api("/api/session/" + S.doc.sid + "/doctor-transcribe", { method: "POST", body: fd }, 90000)
        .then(function (data) {
          if (data.ok && data.transcript) results[i] = data.transcript;
          else if (data.reason) failures.push(data.reason);
        })
        .catch(function (err) { failures.push(err.message); })
        .then(next);
    }

    for (var w = 0; w < limit; w++) workers.push(next());
    return Promise.all(workers).then(function () {
      var joined = results.filter(Boolean);
      if (!joined.length && failures.length) {
        var reason = failures[0];
        if (/key/i.test(reason)) {
          throw new Error("Speech recognition needs a Sarvam API key. Add SARVAM_API_KEY to .env, or use the sample consultation.");
        }
        throw new Error("Speech recognition failed: " + reason);
      }
      return joined;
    });
  }

  async function wavChunks(wav, maxSec) {
    // Only split audio we produced ourselves; anything else goes up whole.
    if (!wav || (wav.type && wav.type.indexOf("wav") < 0)) return [wav];
    if (wav.size <= maxSec * 32000) return [wav];
    var buf = await wav.arrayBuffer();
    var head = buf.slice(0, 44);
    var data = new Uint8Array(buf, 44);
    var step = maxSec * 32000;
    var out = [];
    for (var off = 0; off < data.length; off += step) {
      out.push(makeWav(head, data.subarray(off, Math.min(data.length, off + step))));
    }
    return out;
  }

  function makeWav(head, pcm) {
    var total = 44 + pcm.length;
    var bytes = new Uint8Array(total);
    bytes.set(new Uint8Array(head), 0);
    var dv = new DataView(bytes.buffer);
    dv.setUint32(4, total - 8, true);
    dv.setUint32(40, pcm.length, true);
    bytes.set(pcm, 44);
    return new Blob([bytes], { type: "audio/wav" });
  }

  function sendDoctorText(text) {
    var d = S.doc;
    text = (text || "").trim();
    if (!text) { d.error = "Type what the doctor said first."; render(); return; }
    d.error = "";
    setDocState("analysing");
    render();
    api("/api/session/" + d.sid + "/doctor-text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text }),
    }, 60000).then(function (data) {
      if (!data.ok) throw new Error(data.error || "The report could not be created.");
      d.draft = data.draft;
      d.transcript = data.transcript || text;
      d.note = data.note || "";
      setDocState("idle");
      render();
    }).catch(function (err) {
      setDocState("error");
      d.error = err.message;
      render();
    });
  }

  function submitReport() {
    var d = S.doc;
    var r = d.draft;
    if (!r) return;
    var has = (r.advice || []).some(function (a) { return a && a.trim(); }) ||
      (r.medicines || []).some(function (m) { return m.name; }) ||
      (r.explain || "").trim();
    if (!has) { d.error = "Add at least one line of advice before sending."; render(); return; }
    d.error = "";
    render();
    api("/api/session/" + d.sid + "/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        summary: r.summary || "",
        advice: (r.advice || []).filter(function (a) { return a && a.trim(); }),
        medicines: (r.medicines || []).filter(function (m) { return m.name; }),
        follow_up: r.follow_up || "",
        explain: r.explain || "",
      }),
    }, 120000).then(function (data) {
      d.sent = true;
      d.sendNote = data.fully_translated ? "" :
        "Some lines could not be translated. The patient sees them in English.";
      render();
      loadQueue();
    }).catch(function (err) {
      d.error = err.message;
      render();
    });
  }

  function nextPatient() {
    var q = S.doc.queue || [];
    var next = q.find(function (item) { return item.id !== S.doc.sid; });
    S.doc.sid = null;
    S.doc.patient = null;
    S.doc.draft = null;
    S.doc.sent = false;
    if (next) openPatient(next.id);
    else { render(); loadQueue(); }
  }

  /* --------------------------------------------------------------- click router */

  document.addEventListener("click", function (ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest("[data-act]") : null;
    if (!el) return;
    var act = el.getAttribute("data-act");

    /* One bad action must never take the rest of the screen down with it:
       a thrown error here used to leave the patient on the same page forever. */
    try {
      handleAction(act, el, ev);
    } catch (err) {
      console.error('Action "' + act + '" failed:', err);
      toast("Something went wrong. Please tap again.");
    }
  });

  function handleAction(act, el, ev) {
    if (act === "lang") { ev.preventDefault(); pickLanguage(el.getAttribute("data-lang")); return; }
    if (act === "doctor") { ev.preventDefault(); enterDoctor(); return; }
    if (act === "patient-view") { ev.preventDefault(); leaveDoctor(); return; }
    if (act === "back") { ev.preventDefault(); leaveDoctor(); return; }
    if (act === "change") { ev.preventDefault(); stopEverything(); clearTimers(); S.screen = "home"; S.lang = null; S.sid = null; render(); return; }

    if (act === "hear") { hearQuestion(); return; }
    if (act === "mic") { startPatientMic(); return; }
    if (act === "skip") { skipQuestion(); return; }
    if (act === "type") {
      S.typeOpen = !S.typeOpen;
      render();
      var input = document.getElementById("typeInput");
      if (input) input.focus();
      return;
    }
    if (act === "type-send") { sendTypedAnswer(); return; }

    if (act === "hear-wait") { say(t("waitTitle") + " " + t("waitSub")); return; }
    if (act === "advice-hear") {
      var a = S.advice || {};
      var lines = [];
      if (a.explanation) lines.push(a.explanation);
      (a.advice || []).forEach(function (x) { if (x.text) lines.push(x.text); });
      if (a.follow_up) lines.push(a.follow_up);
      S.speakToken = { cancelled: false };
      Voice.speakAll(lines, S.lang, S.speakToken);
      return;
    }
    if (act === "new") {
      stopEverything();
      clearTimers();
      S.screen = "home"; S.lang = null; S.sid = null; S.advice = null; S.index = 0; S.lastHeard = "";
      render();
      return;
    }

    /* doctor screen */
    if (act === "refresh") { loadQueue(); return; }
    if (act === "open") { openPatient(el.getAttribute("data-sid")); return; }
    if (act === "dmic") { toggleDoctorMic(); return; }
    if (act === "orig") { S.doc.showOrig = !S.doc.showOrig; render(); return; }
    if (act === "dtype") {
      S.doc.typeOpen = !S.doc.typeOpen;
      render();
      var ta = document.getElementById("docType");
      if (ta) ta.focus();
      return;
    }
    if (act === "dtext-send") {
      var box = document.getElementById("docType");
      sendDoctorText(box ? box.value : S.doc.typeText);
      return;
    }
    if (act === "dsample") {
      S.doc.typeOpen = false;
      sendDoctorText(SAMPLE);
      return;
    }
    if (act === "add-advice") {
      S.doc.draft.advice = S.doc.draft.advice || [];
      S.doc.draft.advice.push("");
      render();
      focusLast('[data-list="advice"]');
      return;
    }
    if (act === "del-advice") {
      S.doc.draft.advice.splice(Number(el.getAttribute("data-i")), 1);
      render();
      return;
    }
    if (act === "add-med") {
      S.doc.draft.medicines = S.doc.draft.medicines || [];
      S.doc.draft.medicines.push({ name: "", dose: "", times_per_day: "", when: "", days: "" });
      render();
      focusLast('[data-med="name"]');
      return;
    }
    if (act === "del-med") {
      S.doc.draft.medicines.splice(Number(el.getAttribute("data-i")), 1);
      render();
      return;
    }
    if (act === "submit") { submitReport(); return; }
    if (act === "rerecord") {
      S.doc.draft = null;
      S.doc.transcript = "";
      S.doc.state = "idle";
      S.doc.stateAt = 0;
      render();
      return;
    }
    if (act === "reedit") { S.doc.sent = false; render(); return; }
    if (act === "next") { nextPatient(); return; }
  }

  function focusLast(sel) {
    var all = document.querySelectorAll(sel);
    if (all.length) all[all.length - 1].focus();
  }

  function leaveDoctor() {
    clearInterval(S.doc.poll);
    S.doc.poll = null;
    if (S.screen !== "doctor") return;
    // A long recording is finished (not lost) when the doctor switches tab.
    if (S.doc.state === "recording") stopDoctorRecording();
    var target = S.patientScreenBeforeDoctor || (S.advice ? "advice" : S.sid ? "wait" : "home");
    if (S.advice) target = "advice";
    S.screen = target;
    render();
    if (target === "wait" && S.sid && !S.poll) startWaiting();
    if (target === "advice" && !S.adviceSpoken && S.advice) {
      S.adviceSpoken = true;
      S.speakToken = { cancelled: false };
      Voice.speakAll(adviceLines(S.advice), S.lang, S.speakToken);
    }
  }

  /* --------------------------------------------------------------- input router */

  document.addEventListener("input", function (ev) {
    var el = ev.target;
    if (!el || !el.dataset) return;
    var d = S.doc;
    if (el.id === "typeInput") { S.typeText = el.value; return; }
    if (el.id === "docType") { d.typeText = el.value; return; }
    if (!d.draft) return;
    if (el.dataset.field) { d.draft[el.dataset.field] = el.value; return; }
    if (el.dataset.list === "advice") {
      var i = Number(el.dataset.i);
      if (d.draft.advice[i] != null) d.draft.advice[i] = el.value;
      return;
    }
    if (el.dataset.med) {
      var j = Number(el.dataset.i);
      if (d.draft.medicines[j]) d.draft.medicines[j][el.dataset.med] = el.value;
    }
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter") return;
    if (ev.target && ev.target.id === "typeInput") {
      ev.preventDefault();
      sendTypedAnswer();
    }
  });

  window.addEventListener("hashchange", function () {
    if (location.hash.indexOf("/doctor") >= 0) enterDoctor();
  });

  window.addEventListener("beforeunload", function () {
    Voice.cancel();
    Voice.stopSpeaking();
  });

  /* --------------------------------------------------------------------- boot */

  function boot() {
    /* Surface a broken script instead of leaving a page that silently ignores taps. */
    window.addEventListener("error", function (ev) {
      try { toast("Error: " + (ev.message || "a script failed to run")); } catch (e) {}
    });

    api("/api/health", {}, 12000).then(function (h) {
      S.health = h;
      if (S.screen === "home") render();
    }).catch(function () { /* the app still works offline */ });

    if (location.hash.indexOf("/doctor") >= 0) {
      enterDoctor();
    } else {
      render();
    }
  }

  boot();
})();