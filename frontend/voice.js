/* Voice: Sarvam audio in, Sarvam audio out.
 *
 * Two hard-won rules are baked in here:
 *  1. The microphone stream is opened ONCE and kept alive for the whole visit.
 *     Re-opening getUserMedia per tap is what made the doctor's mic switch itself off.
 *  2. Nothing here has a recording time limit. The caller decides when to stop.
 *     The only automatic stop is an optional silence detector, and the doctor's
 *     recorder is created with autoStop disabled.
 */
(function () {
  "use strict";

  /* ---------------------------------------------------------------- audio out */

  const blobs = new Map();      // key -> object URL  ("none" means: no Sarvam audio)
  const pending = new Map();    // key -> Promise
  let current = null;           // { audio, stop }
  let browserVoiceWarned = false;

  function keyFor(text, lang) {
    return lang + "\u0000" + text;
  }

  function ttsUrl(text, lang) {
    return "/api/tts?lang=" + encodeURIComponent(lang) +
      "&text=" + encodeURIComponent(text);
  }

  function load(text, lang) {
    const key = keyFor(text, lang);
    if (blobs.has(key)) {
      const v = blobs.get(key);
      return Promise.resolve(v === "none" ? null : v);
    }
    if (pending.has(key)) return pending.get(key);
    const p = fetch(ttsUrl(text, lang), { cache: "force-cache" })
      .then(function (r) {
        if (!r.ok || r.status === 204) return null;
        const ct = r.headers.get("content-type") || "";
        if (!/audio\//.test(ct)) return null;
        return r.blob();
      })
      .then(function (blob) {
        if (!blob || blob.size < 512) {
          blobs.set(key, "none");
          return null;
        }
        const url = URL.createObjectURL(blob);
        blobs.set(key, url);
        return url;
      })
      .catch(function () {
        blobs.set(key, "none");
        return null;
      })
      .then(function (url) {
        pending.delete(key);
        return url;
      });
    pending.set(key, p);
    return p;
  }

  function browserSay(text, lang) {
    return new Promise(function (resolve) {
      const synth = window.speechSynthesis;
      if (!synth) return resolve();
      const meta = (window.LANGS || {})[lang] || {};
      const want = (meta.bcp || lang).toLowerCase();
      const voices = synth.getVoices() || [];
      const match = voices.find(function (v) {
        return (v.lang || "").toLowerCase().replace("_", "-").indexOf(want) === 0;
      });
      if (!match && !browserVoiceWarned) {
        browserVoiceWarned = true;
        toast("Device voice is being used for this language.");
      }
      const u = new SpeechSynthesisUtterance(text);
      if (match) u.voice = match;
      u.lang = meta.bcp || lang;
      u.rate = 0.95;
      u.pitch = 1.02;
      u.onend = function () { resolve(); };
      u.onerror = function () { resolve(); };
      // Safety net: some engines never fire onend.
      setTimeout(resolve, Math.max(3000, text.length * 90));
      synth.speak(u);
    });
  }

  function toast(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.classList.remove("show"); }, 4200);
  }

  function stopSpeaking() {
    if (current) {
      try { current.audio.pause(); } catch (e) { /* ignore */ }
      current = null;
    }
    if (window.speechSynthesis) {
      try { window.speechSynthesis.cancel(); } catch (e) { /* ignore */ }
    }
  }

  /* Speak one string. Resolves when playback ends (or immediately if it fails). */
  function speak(text, lang) {
    stopSpeaking();
    if (!text) return Promise.resolve();
    return load(text, lang).then(function (url) {
      if (!url) return browserSay(text, lang);
      return new Promise(function (resolve) {
        const audio = new Audio(url);
        audio.preload = "auto";
        let done = false;
        const finish = function () {
          if (done) return;
          done = true;
          if (current && current.audio === audio) current = null;
          resolve();
        };
        audio.onended = finish;
        audio.onerror = function () {
          finish();
          browserSay(text, lang);
        };
        current = { audio: audio, stop: finish };
        const p = audio.play();
        if (p && p.catch) {
          p.catch(function () {
            finish();
            browserSay(text, lang);
          });
        }
        // If the clip never actually starts, do not hang the flow.
        setTimeout(function () {
          if (!done && audio.currentTime === 0) {
            finish();
          }
        }, 9000);
      });
    });
  }

  /* Speak a list one after another, stopping early if the screen changed. */
  function speakAll(lines, lang, token) {
    return lines.reduce(function (chain, line) {
      return chain.then(function () {
        if (token && token.cancelled) return;
        return speak(line, lang);
      });
    }, Promise.resolve());
  }

  function prefetch(lines, lang) {
    (lines || []).forEach(function (t) { if (t) load(t, lang); });
  }

  function unlock() {
    // Called from a real tap so later playback is not blocked by autoplay rules.
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      const b = ctx.createBuffer(1, 1, 22050);
      const s = ctx.createBufferSource();
      s.buffer = b;
      s.connect(ctx.destination);
      s.start(0);
      setTimeout(function () { try { ctx.close(); } catch (e) {} }, 120);
    } catch (e) { /* ignore */ }
  }

  /* ----------------------------------------------------------------- audio in */

  let stream = null;
  let audioCtx = null;
  let active = null;   // the recorder currently running

  async function ensureStream() {
    if (stream && stream.getAudioTracks().some(function (t) { return t.readyState === "live"; })) {
      return stream;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error("This browser cannot use the microphone.");
    }
    stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
      video: false,
    });
    return stream;
  }

  function pickMime() {
    const candidates = [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ];
    for (let i = 0; i < candidates.length; i++) {
      if (window.MediaRecorder && MediaRecorder.isTypeSupported(candidates[i])) {
        return candidates[i];
      }
    }
    return "";
  }

  async function toWav(blob) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return null;
    const buf = await blob.arrayBuffer();
    if (!audioCtx) audioCtx = new Ctx();
    let decoded;
    try {
      decoded = await audioCtx.decodeAudioData(buf.slice(0));
    } catch (e) {
      return null;   // leave it to the server / browser
    }
    const target = 16000;
    const ch = decoded.numberOfChannels;
    const src = decoded.getChannelData(0);
    const mix = new Float32Array(src.length);
    for (let c = 0; c < ch; c++) {
      const d = decoded.getChannelData(c);
      for (let i = 0; i < d.length; i++) mix[i] += d[i] / ch;
    }
    // Resample to 16 kHz (Sarvam's sweet spot) with linear interpolation.
    const ratio = decoded.sampleRate / target;
    const outLen = Math.max(1, Math.floor(mix.length / ratio));
    const out = new Float32Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const pos = i * ratio;
      const i0 = Math.floor(pos);
      const i1 = Math.min(mix.length - 1, i0 + 1);
      const f = pos - i0;
      out[i] = mix[i0] * (1 - f) + mix[i1] * f;
    }
    // Normalise so quiet speakers still transcribe well.
    let peak = 0;
    for (let i = 0; i < out.length; i++) {
      const a = Math.abs(out[i]);
      if (a > peak) peak = a;
    }
    const gain = peak > 0.02 ? Math.min(6, 0.92 / peak) : 1;
    const bytes = 44 + out.length * 2;
    const dv = new DataView(new ArrayBuffer(bytes));
    const w = function (o, s) { for (let i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i)); };
    w(0, "RIFF"); dv.setUint32(4, bytes - 8, true); w(8, "WAVE");
    w(12, "fmt "); dv.setUint32(16, 16, true); dv.setUint16(20, 1, true);
    dv.setUint16(22, 1, true); dv.setUint32(24, target, true);
    dv.setUint32(28, target * 2, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true);
    w(36, "data"); dv.setUint32(40, out.length * 2, true);
    let o = 44;
    for (let i = 0; i < out.length; i++) {
      let s = out[i] * gain;
      s = Math.max(-1, Math.min(1, s));
      dv.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      o += 2;
    }
    return new Blob([dv.buffer], { type: "audio/wav" });
  }

  /* Start recording.
     opts.autoStop   - stop after the speaker goes quiet (patient answers only)
     opts.silenceMs  - how long quiet counts as "finished"
     opts.maxMs      - absolute ceiling; omit for no ceiling
     opts.onTick     - receives elapsed milliseconds every 100 ms
     Returns a handle: { stop(), promise, startedAt, mime }               */
  async function start(opts) {
    opts = opts || {};
    const mic = await ensureStream();
    const mime = pickMime();
    const rec = mime ? new MediaRecorder(mic, { mimeType: mime }) : new MediaRecorder(mic);
    const chunks = [];
    rec.ondataavailable = function (e) { if (e.data && e.data.size) chunks.push(e.data); };

    let stopped = false;
    let spokeAt = 0;
    let quietSince = 0;
    let monitor = null;
    let timer = null;
    const startedAt = Date.now();

    const handle = {
      startedAt: startedAt,
      mime: mime,
      stop: function () {
        if (stopped) return;
        stopped = true;
        if (monitor) { clearInterval(monitor); monitor = null; }
        if (timer) { clearInterval(timer); timer = null; }
        try { rec.stop(); } catch (e) { /* ignore */ }
      },
    };

    handle.promise = new Promise(function (resolve, reject) {
      rec.onerror = function (e) {
        handle.stop();
        reject(e.error || new Error("Recording failed."));
      };
      rec.onstop = async function () {
        if (monitor) { clearInterval(monitor); monitor = null; }
        if (timer) { clearInterval(timer); timer = null; }
        const raw = new Blob(chunks, { type: mime || "audio/webm" });
        const wav = await toWav(raw).catch(function () { return null; });
        resolve({ wav: wav, raw: raw, ms: Date.now() - startedAt });
      };
      rec.start(200);

      if (opts.onTick) {
        timer = setInterval(function () { opts.onTick(Date.now() - startedAt); }, 100);
      }

      if (!opts.autoStop) return;

      // Silence detection for patient answers.
      try {
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (!audioCtx) audioCtx = new Ctx();
        const src = audioCtx.createMediaStreamSource(mic);
        const an = audioCtx.createAnalyser();
        an.fftSize = 1024;
        src.connect(an);
        const data = new Float32Array(an.fftSize);
        monitor = setInterval(function () {
          an.getFloatTimeDomainData(data);
          let sum = 0;
          for (let i = 0; i < data.length; i++) sum += data[i] * data[i];
          const rms = Math.sqrt(sum / data.length);
          const now = Date.now();
          if (rms > 0.012) {
            spokeAt = now;
            quietSince = 0;
          } else if (spokeAt) {
            if (!quietSince) quietSince = now;
            else if (now - quietSince > (opts.silenceMs || 1500)) handle.stop();
          }
          const ceiling = opts.maxMs || 15000;
          if (now - startedAt > ceiling) handle.stop();
          if (!spokeAt && now - startedAt > 6000) handle.stop();
        }, 100);
      } catch (e) {
        // No analyser: fall back to a fixed ceiling so the screen never hangs.
        timer = timer || setInterval(function () {
          if (Date.now() - startedAt > (opts.maxMs || 12000)) handle.stop();
        }, 200);
      }
    });

    active = handle;
    return handle;
  }

  function cancel() {
    if (active) {
      active.stop();
      active = null;
    }
  }

  window.Voice = {
    speak: speak,
    speakAll: speakAll,
    prefetch: prefetch,
    stopSpeaking: stopSpeaking,
    start: start,
    cancel: cancel,
    unlock: unlock,
    toWav: toWav,
    ensureStream: ensureStream,
    say: browserSay,
    toast: toast,
  };
})();
