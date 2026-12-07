/* Deon's voice (see services/mascot.py). Installed once per browser tab.
   Reads what Deon would say from data-* attributes on the .da-mascot element,
   so Python only has to draw the mascot. Uses the browser's built-in speech
   synthesis: free, no API key, nothing is sent to a server. */
(function () {
  if (window.__deonVoice) { return; }
  window.__deonVoice = true;
  var synth = window.speechSynthesis;
  if (!synth) { return; }

  // Deon is a boy, and a cute one. Browsers do not say whether a voice is male,
  // so voices are picked by name. Edit these lists to change who Deon sounds like.
  var MALE_NAMES = [
    'guy', 'andrew', 'brian', 'christopher', 'eric', 'ryan', 'roger', 'steffan',
    'davis', 'jason', 'tony', 'david', 'mark', 'james', 'george', 'daniel',
    'alex', 'fred', 'aaron', 'arthur', 'male'
  ];
  var FEMALE_NAMES = [
    'zira', 'aria', 'jenny', 'jane', 'sara', 'ana', 'emma', 'michelle', 'libby',
    'sonia', 'susan', 'hazel', 'samantha', 'karen', 'moira', 'tessa', 'heera',
    'linda', 'female'
  ];
  var PITCH = 1.3;  // 1 = normal, higher = cuter (0 to 2)
  var RATE = 1.08;  // 1 = normal speed

  var token = 0;

  function hasName(list, name) {
    return list.some(function (n) { return name.indexOf(n) !== -1; });
  }

  function pickVoice() {
    var voices = synth.getVoices() || [];
    var english = voices.filter(function (v) { return /^en[-_]/i.test(v.lang); });
    var notFemale = english.filter(function (v) {
      return !hasName(FEMALE_NAMES, v.name.toLowerCase());
    });
    var male = notFemale.filter(function (v) {
      return hasName(MALE_NAMES, v.name.toLowerCase());
    });
    // Among male voices, prefer the natural-sounding ones, then US English.
    male.sort(function (a, b) {
      function rank(v) {
        return (/natural|online/i.test(v.name) ? 2 : 0) + (/^en[-_]us/i.test(v.lang) ? 1 : 0);
      }
      return rank(b) - rank(a);
    });
    var chosen = male[0] || notFemale[0] || english[0] || null;
    window.__deonVoiceName = chosen ? chosen.name : '(browser default)';
    return chosen;
  }

  function stop() {
    token += 1;
    synth.cancel();
  }

  function speak(text) {
    if (!text) { return; }
    var mine = ++token;
    synth.cancel();
    window.setTimeout(function () {
      if (mine !== token) { return; }
      var u = new SpeechSynthesisUtterance(text);
      u.lang = 'en-US';
      u.rate = RATE;
      u.pitch = PITCH;
      var voice = pickVoice();
      if (voice) { u.voice = voice; }
      synth.speak(u);
    }, 60);
  }

  // Clicking Deon says his line again (only when his voice is on).
  document.addEventListener('click', function (e) {
    var fig = e.target && e.target.closest ? e.target.closest('.da-mascot-fig') : null;
    if (!fig) { return; }
    var m = fig.closest('.da-mascot');
    if (m && m.dataset.voice === 'on') { speak(m.dataset.say); }
  }, true);

  // New AI state (thinking / talking / error): say it. Muting stops speech at once.
  // The page-load greeting is never spoken on its own: browsers block that anyway.
  var lastKey = null;
  var wasOn = false;
  var queued = false;

  function check() {
    queued = false;
    var m = document.querySelector('.da-mascot');
    if (!m) { return; }
    var on = m.dataset.voice === 'on';
    var key = m.dataset.state + '|' + m.dataset.say;
    if (!on) {
      if (wasOn) { stop(); }
      wasOn = false;
      lastKey = key;
      return;
    }
    wasOn = true;
    if (key !== lastKey) {
      lastKey = key;
      if (m.dataset.auto === '1') { speak(m.dataset.say); }
    }
  }

  new MutationObserver(function () {
    if (!queued) {
      queued = true;
      window.requestAnimationFrame(check);
    }
  }).observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ['data-voice', 'data-say', 'data-state']
  });
  check();
})();
