/* Voice: Sarvam audio in, Sarvam audio out.
 *
 * Rules that keep the audio clean:
 *  1. ONE <audio> element and ONE device voice for the whole page, so two lines
 *     of speech can never talk over each other.
 *  2. A new line cancels the old one and waits for it to stop before starting.
 *  3. Recording silences playback first, so the mic never records the app.
 *  4. The microphone stream is opened once and kept alive for the whole visit.
 *     Nothing here has a recording time limit; the caller decides when to stop.
 *  5. This file is safe to load twice: the second copy does nothing.
 */
(function () {
  "use strict";

  if (window.Voice && window.Voice.engine === "mivani-2") return;

  /* ---------------------------------------------------------------- audio out */

  var blobs = new Map();     // key -> object URL ("none" means: no Sarvam audio)
  var pending = new Map();   // key -> Promise
  var session = 0;           // bumps on every new line of speech and every stop
  var inflight = null;       // settles the line of speech that is playing now
  var audio = null;          // the one and only audio element
  var browserVoiceWarned = false;

  function keyFor(text, lang) {
    return lang + "\u0000" + text;
  }

  function ttsUrl(text, lang) {
    return "/api/tts?lang=" + encodeURIComponent(lang) +
      "&text=" + encodeURIComponent(text);
  }

  /* One shared element. An element can only play one clip at a time, which is
     what makes overlap impossible. */
  function element() {
    if (audio) return audio;

    audio = document.createElement("audio");
    audio.preload = "auto";
    audio.setAttribute("playsinline", "");
    audio.setAttribute("webkit-playsinline", "");
    audio.style.display = "none";
    (document.body || document.documentElement).appendChild(audio);
    return audio;
  }

  /* 0.05 s of silence, used once per visit to unlock playback on mobile. */
  function silentUrl() {
    var rate = 8000, frames = 400, bytes = 44 + frames * 2;
    var dv = new DataView(new ArrayBuffer(bytes));
    var w = function (o, s) {
      for (var i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i));
    };

    w(0, "RIFF");
    dv.setUint32(4, bytes - 8, true);
    w(8, "WAVE");
    w(12, "fmt ");
    dv.setUint32(16, 16, true);
    dv.setUint16(20, 1, true);
    dv.setUint16(22, 1, true);
    dv.setUint32(24, rate, true);
    dv.setUint32(28, rate * 2, true);
    dv.setUint16(32, 2, true);
    dv.setUint16(34, 16, true);
    w(36, "data");
    dv.setUint32(40, frames * 2, true);

    return URL.createObjectURL(new Blob([dv.buffer], { type: "audio/wav" }));
  }

  /* Pause and unload everything that could still be making noise. */
  function teardown() {
    var settle = inflight;
    inflight = null;

    if (audio) {
      audio.onended = null;
      audio.onplaying = null;
      audio.onerror = null;

      try { audio.pause(); } catch (e) {}

      try {
        audio.removeAttribute("src");
        audio.load();
      } catch (e) {}
    }

    if (window.speechSynthesis) {
      try { window.speechSynthesis.cancel(); } catch (e) {}
    }

    if (settle) {
      try { settle(); } catch (e) {}
    }
  }

  /* Invalidate every earlier request and stop the sound immediately. */
  function stopSpeaking() {
    session += 1;
    teardown();
  }

  function load(text, lang) {
    var key = keyFor(text, lang);

    if (blobs.has(key)) {
      var v = blobs.get(key);
      return Promise.resolve(v === "none" ? null : v);
    }

    if (pending.has(key)) return pending.get(key);

    var p = fetch(ttsUrl(text, lang), { cache: "force-cache" })
      .then(function (r) {
        if (!r.ok || r.status === 204) return null;

        var ct = r.headers.get("content-type") || "";
        if (!/audio\//.test(ct)) return null;

        return r.blob();
      })
      .then(function (blob) {
        if (!blob || blob.size < 512) {
          blobs.set(key, "none");
          return null;
        }

        var url = URL.createObjectURL(blob);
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

  function toast(msg) {
    var el = document.getElementById("toast");
    if (!el) return;

    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toast._t);

    toast._t = setTimeout(function () {
      el.classList.remove("show");
    }, 4200);
  }

  /* Play one Sarvam clip on the shared element.
     Resolves true when it finished, false when it could not play at all. */
  function playClip(url, mySession) {
    return new Promise(function (resolve) {
      if (mySession !== session) return resolve(false);

      var el = element();
      var settled = false;
      var started = false;
      var watchdog = null;

      function finish(played) {
        if (settled) return;

        settled = true;
        clearTimeout(watchdog);

        el.onended = null;
        el.onplaying = null;
        el.onerror = null;

        if (inflight === finish) inflight = null;

        if (!played) {
          try { el.pause(); } catch (e) {}

          try {
            el.removeAttribute("src");
            el.load();
          } catch (e) {}
        }

        resolve(played);
      }

      inflight = finish;

      el.onended = function () { finish(true); };

      el.onplaying = function () {
        started = true;
        clearTimeout(watchdog);
      };

      el.onerror = function () { finish(false); };

      try { el.pause(); } catch (e) {}

      el.src = url;

      try { el.currentTime = 0; } catch (e) {}

      var p;

      try {
        p = el.play();
      } catch (e) {
        finish(false);
        return;
      }

      if (p && p.then) {
        p.then(function () {
          started = true;
          clearTimeout(watchdog);
        }).catch(function () {
          finish(false);
        });
      }

      /* Nothing out of the speaker after ten seconds: give up on this clip and
         let the device voice take over. */
      watchdog = setTimeout(function () {
        if (!settled && (!started || el.paused)) finish(false);
      }, 10000);
    });
  }

  /* Device voice, used only when Sarvam audio is unavailable.
     The caller guarantees that no clip is playing. */
  function sayDevice(text, lang, mySession) {
    return new Promise(function (resolve) {
      var synth = window.speechSynthesis;
      if (!synth || mySession !== session) return resolve();

      try { synth.cancel(); } catch (e) {}

      var meta = (window.LANGS || {})[lang] || {};
      var want = String(meta.bcp || lang || "en").toLowerCase().split("-")[0];
      var voices = synth.getVoices ? (synth.getVoices() || []) : [];

      var match = voices.filter(function (v) {
        return (v.lang || "").toLowerCase().replace("_", "-").indexOf(want) === 0;
      })[0];

      if (!match && !browserVoiceWarned) {
        browserVoiceWarned = true;
        toast("Device voice is being used for this language.");
      }

      var u = new SpeechSynthesisUtterance(String(text));

      if (match) u.voice = match;

      u.lang = meta.bcp || lang;
      u.rate = 0.95;
      u.pitch = 1.02;

      var settled = false;
      var safety;

      function finish() {
        if (settled) return;

        settled = true;
        clearTimeout(safety);

        if (inflight === finish) inflight = null;

        resolve();
      }

      inflight = finish;

      u.onend = finish;
      u.onerror = finish;

      safety = setTimeout(finish, Math.max(4000, String(text).length * 130));

      /* A short gap after cancel() stops Chrome from swallowing the utterance. */
      setTimeout(function () {
        if (mySession !== session) return finish();

        try {
          if (synth.paused) synth.resume();
          synth.speak(u);
        } catch (e) {
          finish();
        }
      }, 40);
    });
  }

  /* One line of speech: Sarvam clip, with the device voice as a fallback. */
  function playOne(text, lang, mySession) {
    if (mySession !== session) return Promise.resolve();

    return load(text, lang).then(function (url) {
      if (mySession !== session) return;

      if (!url) return sayDevice(text, lang, mySession);

      return playClip(url, mySession).then(function (played) {
        if (played || mySession !== session) return;
        return sayDevice(text, lang, mySession);
      });
    });
  }

  /* Speak one string. Only the newest request is allowed to play. */
  function speak(text, lang) {
    stopSpeaking();

    var mySession = session;
    if (!text) return Promise.resolve();

    return playOne(String(text), lang || "te", mySession);
  }

  /* Speak a list, one line after another, with no overlap between lines.
     Stops early when the screen changes or a newer playback takes over. */
  function speakAll(lines, lang, token) {
    stopSpeaking();

    var mySession = session;
    var list = (lines || []).filter(function (line) {
      return line && String(line).trim();
    });

    return list.reduce(function (chain, line) {
      return chain.then(function () {
        if (mySession !== session) return;
        if (token && token.cancelled) return;

        return playOne(String(line), lang || "te", mySession);
      });
    }, Promise.resolve());
  }

  /* Device voice only, for callers that ask for it explicitly. */
  function say(text, lang) {
    stopSpeaking();

    var mySession = session;
    if (!text) return Promise.resolve();

    return sayDevice(String(text), lang || "te", mySession);
  }

  function prefetch(lines, lang) {
    (lines || []).forEach(function (t) {
      if (t) load(t, lang);
    });
  }

  function unlock() {
    // Called from a real tap so later playback is not blocked by autoplay rules.
    try {
      var Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;

      var ctx = new Ctx();
      var b = ctx.createBuffer(1, 1, 22050);
      var s = ctx.createBufferSource();

      s.buffer = b;
      s.connect(ctx.destination);
      s.start(0);

      setTimeout(function () {
        try { ctx.close(); } catch (e) {}
      }, 120);
    } catch (e) {
      // Ignore audio unlock errors.
    }

    // Prime the shared element too; it is silent, so nothing is heard.
    if (inflight || !document.body) return;

    try {
      var el = element();
      var url = silentUrl();

      el.onended = function () {
        el.onended = null;

        try {
          el.pause();
          el.removeAttribute("src");
          el.load();
        } catch (e) {}

        URL.revokeObjectURL(url);
      };

      el.src = url;

      var p = el.play();

      if (p && p.catch) {
        p.catch(function () {
          try {
            el.removeAttribute("src");
            el.load();
          } catch (e) {}
        });
      }
    } catch (e) {
      // Ignore audio unlock errors.
    }
  }

  /* ----------------------------------------------------------------- audio in */

  var stream = null;
  var audioCtx = null;
  var active = null;

  async function ensureStream() {
    if (stream && stream.getAudioTracks().some(function (t) {
      return t.readyState === "live";
    })) {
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
    var candidates = [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ];

    for (var i = 0; i < candidates.length; i++) {
      if (window.MediaRecorder && MediaRecorder.isTypeSupported(candidates[i])) {
        return candidates[i];
      }
    }

    return "";
  }

  async function toWav(blob) {
    var Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return null;

    var buf = await blob.arrayBuffer();
    if (!audioCtx) audioCtx = new Ctx();

    var decoded;

    try {
      decoded = await audioCtx.decodeAudioData(buf.slice(0));
    } catch (e) {
      return null;
    }

    var target = 16000;
    var ch = decoded.numberOfChannels;
    var src = decoded.getChannelData(0);
    var mix = new Float32Array(src.length);

    for (var c = 0; c < ch; c++) {
      var d = decoded.getChannelData(c);

      for (var i = 0; i < d.length; i++) {
        mix[i] += d[i] / ch;
      }
    }

    // Resample to 16 kHz using linear interpolation.
    var ratio = decoded.sampleRate / target;
    var outLen = Math.max(1, Math.floor(mix.length / ratio));
    var out = new Float32Array(outLen);

    for (var j = 0; j < outLen; j++) {
      var pos = j * ratio;
      var i0 = Math.floor(pos);
      var i1 = Math.min(mix.length - 1, i0 + 1);
      var f = pos - i0;

      out[j] = mix[i0] * (1 - f) + mix[i1] * f;
    }

    // Normalise audio volume.
    var peak = 0;

    for (var k = 0; k < out.length; k++) {
      var a = Math.abs(out[k]);
      if (a > peak) peak = a;
    }

    var gain = peak > 0.02 ? Math.min(6, 0.92 / peak) : 1;
    var bytes = 44 + out.length * 2;
    var dv = new DataView(new ArrayBuffer(bytes));

    var w = function (o, s) {
      for (var n = 0; n < s.length; n++) dv.setUint8(o + n, s.charCodeAt(n));
    };

    w(0, "RIFF");
    dv.setUint32(4, bytes - 8, true);
    w(8, "WAVE");
    w(12, "fmt ");
    dv.setUint32(16, 16, true);
    dv.setUint16(20, 1, true);
    dv.setUint16(22, 1, true);
    dv.setUint32(24, target, true);
    dv.setUint32(28, target * 2, true);
    dv.setUint16(32, 2, true);
    dv.setUint16(34, 16, true);
    w(36, "data");
    dv.setUint32(40, out.length * 2, true);

    var o = 44;

    for (var m = 0; m < out.length; m++) {
      var s = out[m] * gain;
      s = Math.max(-1, Math.min(1, s));
      dv.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      o += 2;
    }

    return new Blob([dv.buffer], { type: "audio/wav" });
  }

  /* Start recording.
     opts.autoStop   - stop after the speaker goes quiet
     opts.silenceMs  - how long quiet counts as finished
     opts.maxMs      - absolute ceiling
     opts.onTick     - receives elapsed milliseconds every 100 ms
     Returns a handle: { stop(), promise, startedAt, mime }
  */
  async function start(opts) {
    opts = opts || {};

    /* Recording must never capture the app's own voice. */
    stopSpeaking();

    if (active) {
      try { active.stop(); } catch (e) {}
      active = null;
    }

    var mic = await ensureStream();
    var mime = pickMime();

    var rec = mime
      ? new MediaRecorder(mic, { mimeType: mime })
      : new MediaRecorder(mic);

    var chunks = [];

    rec.ondataavailable = function (e) {
      if (e.data && e.data.size) chunks.push(e.data);
    };

    var stopped = false;
    var spokeAt = 0;
    var quietSince = 0;
    var monitor = null;
    var timer = null;
    var source = null;

    var startedAt = Date.now();

    function halt() {
      if (monitor) {
        clearInterval(monitor);
        monitor = null;
      }

      if (timer) {
        clearInterval(timer);
        timer = null;
      }

      if (source) {
        try { source.disconnect(); } catch (e) {}
        source = null;
      }
    }

    var handle = {
      startedAt: startedAt,
      mime: mime,

      stop: function () {
        if (stopped) return;

        stopped = true;
        halt();

        try {
          rec.stop();
        } catch (e) {
          // Ignore recording cleanup errors.
        }
      },
    };

    handle.promise = new Promise(function (resolve, reject) {
      rec.onerror = function (e) {
        handle.stop();
        reject(e.error || new Error("Recording failed."));
      };

      rec.onstop = async function () {
        halt();

        if (active === handle) active = null;

        var raw = new Blob(chunks, { type: mime || "audio/webm" });

        var wav = await toWav(raw).catch(function () {
          return null;
        });

        resolve({
          wav: wav,
          raw: raw,
          ms: Date.now() - startedAt,
        });
      };

      rec.start(200);

      if (opts.onTick) {
        timer = setInterval(function () {
          opts.onTick(Date.now() - startedAt);
        }, 100);
      }

      if (!opts.autoStop) return;

      // Silence detection for patient answers.
      try {
        var Ctx = window.AudioContext || window.webkitAudioContext;

        if (!audioCtx) audioCtx = new Ctx();
        if (audioCtx.state === "suspended") audioCtx.resume().catch(function () {});

        source = audioCtx.createMediaStreamSource(mic);

        var an = audioCtx.createAnalyser();

        an.fftSize = 1024;
        source.connect(an);

        var data = new Float32Array(an.fftSize);

        monitor = setInterval(function () {
          an.getFloatTimeDomainData(data);

          var sum = 0;

          for (var i = 0; i < data.length; i++) {
            sum += data[i] * data[i];
          }

          var rms = Math.sqrt(sum / data.length);
          var now = Date.now();

          if (rms > 0.012) {
            spokeAt = now;
            quietSince = 0;
          } else if (spokeAt) {
            if (!quietSince) {
              quietSince = now;
            } else if (now - quietSince > (opts.silenceMs || 1500)) {
              handle.stop();
            }
          }

          var ceiling = opts.maxMs || 15000;

          if (now - startedAt > ceiling) handle.stop();
          if (!spokeAt && now - startedAt > 6000) handle.stop();
        }, 100);

      } catch (e) {
        // Fall back to a fixed ceiling if analyser is unavailable.
        timer = timer || setInterval(function () {
          if (Date.now() - startedAt > (opts.maxMs || 12000)) {
            handle.stop();
          }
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
    engine: "mivani-2",
    speak: speak,
    speakAll: speakAll,
    prefetch: prefetch,
    stopSpeaking: stopSpeaking,
    start: start,
    cancel: cancel,
    unlock: unlock,
    toWav: toWav,
    ensureStream: ensureStream,
    say: say,
    toast: toast,
  };

})();