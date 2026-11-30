/* Inline SVG icons. No icon font, no network request. */
(function () {
  function svg(paths, extra) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"' + (extra || "") + ">" + paths + "</svg>";
  }
  window.Icons = {
    mic: svg('<path d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3z"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/><path d="M8 21h8"/>'),
    stop: svg('<rect x="7" y="7" width="10" height="10" rx="2.2" fill="currentColor" stroke="none"/>'),
    speaker: svg('<path d="M4 9.5h3l4-3.5v12l-4-3.5H4z"/><path d="M15.5 9a4 4 0 0 1 0 6"/><path d="M18 6.5a7.5 7.5 0 0 1 0 11"/>'),
    check: svg('<path d="M4.5 12.5l4.5 4.5L19.5 6.5"/>'),
    chevron: svg('<path d="M9 6l6 6-6 6"/>'),
    back: svg('<path d="M15 5l-7 7 7 7"/>'),
    patient: svg('<circle cx="12" cy="8" r="3.2"/><path d="M5 20a7 7 0 0 1 14 0"/>'),
    stethoscope: svg('<path d="M6 3v5a4 4 0 0 0 8 0V3"/><path d="M10 15v1a4 4 0 0 0 8 0v-2"/><circle cx="18" cy="11.5" r="2.5"/>'),
    refresh: svg('<path d="M20 11a8 8 0 1 0-2.6 6.7"/><path d="M20 4.5V11h-6"/>'),
    plus: svg('<path d="M12 5v14"/><path d="M5 12h14"/>'),
    trash: svg('<path d="M4 7h16"/><path d="M9.5 7V5h5v2"/><path d="M6.5 7l1 13h9l1-13"/>'),
    pill: svg('<rect x="3" y="9" width="18" height="7" rx="3.5" transform="rotate(-40 12 12)"/><path d="M8.5 8.5l7 7" transform="rotate(-40 12 12)"/>'),
    clock: svg('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>'),
    file: svg('<path d="M6 3.5h7l5 5V20a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1z"/><path d="M13 3.5V9h5"/><path d="M9 13h6"/><path d="M9 17h4"/>'),
    sparkle: svg('<path d="M12 3.5l1.9 4.6 4.6 1.9-4.6 1.9L12 16.5l-1.9-4.6L5.5 10l4.6-1.9z"/><path d="M18.5 16.5l.8 2 .2.8-2-.8-2 .8.9-2.8z"/>'),
    ear: svg('<path d="M8 9a4 4 0 1 1 8 0c0 2.4-2 3-2 4.8a2.4 2.4 0 0 1-4.4 1.3"/><path d="M6 20a7 7 0 0 1-1-3"/>'),
    keyboard: svg('<rect x="2.5" y="6.5" width="19" height="11" rx="2.4"/><path d="M6 10h.01M9.5 10h.01M13 10h.01M16.5 10h.01M7.5 14h9"/>'),
  };
})();
