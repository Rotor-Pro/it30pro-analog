// The way into update mode, played on the flash beside the steps while step 5 is open.
//
// The pictures (walk.png in the img folder) are what Godox's stock firmware draws, recorded in the emulator by tools/mkwalk.py;
// walk-data.js says in which order they come and where the finger was. The firmware draws one picture per reading
// of the finger and the recording has about ten samples per picture, so 2.6 ms a sample plays a swipe at about
// 38 pictures a second.
'use strict';

const WALK_LINES = ['Swipe down from the top edge of the flash\'s screen.', 'Tap the list icon.',
  'Swipe left to the last one, <b>Device Info</b>, and tap it.', 'Plug in the USB cable. An <b>Upgrade</b> button appears.',
  'Tap <b>Upgrade</b>. The flash restarts in update mode.'];

const walk = (() => {
  const OF = [0, 1, 2, 2, 3, 4];                       // recorded step -> line
  const MS = [2.6, 2.6, 2.6, 2.6, 15, 2.6];            // ms per sample; the wait for the Upgrade button is shortened
  const TAP = 450, TAPS = [1, 3, 5];                   // a tap's finger stays this long, so that it is seen
  const GAP = 320, HOLD = 1100, END = 3200;            // ms: between two gestures, after a line, on the last picture

  // the recording as moments in time: { t, f(picture), x, y, step, line }
  const down = {}, keys = [];
  let length = 0;
  WALK.line.forEach(e => { if (e[1] >= 0) down[e[3]] = (down[e[3]] || 0) + e[4]; });
  WALK.line.forEach(([f, x, y, step, count], i) => {
    keys.push({ t: length, f, x, y, step, line: OF[step] });
    length += count * (x >= 0 && TAPS.includes(step) ? TAP / down[step] : MS[step]);
    const next = WALK.line[i + 1];
    if (next && OF[next[3]] !== OF[step]) length += HOLD;
    else if (next && x < 0 && next[1] >= 0) length += GAP;
  });
  const starts = WALK_LINES.map((_, n) => keys.find(k => k.line === n).t);

  const el = id => document.getElementById(id);
  const s = { at: 0, last: 0, raf: 0, playing: false, line: -1, picture: -1, on: false };
  let sheet = null;

  function paint() {
    const glass = el('glass'), back = glass.parentNode, dot = el('dot');
    let i = keys.length - 1;
    while (i > 0 && keys[i].t > s.at) i--;
    const k = keys[i], n = keys[i + 1], end = s.at >= length;
    if (k.f !== s.picture && sheet.complete && sheet.naturalWidth) {
      el('wcan').getContext('2d').drawImage(sheet, (k.f % WALK.cols) * 320, Math.floor(k.f / WALK.cols) * 172, 320, 172, 0, 0, 320, 172);
      s.picture = k.f;
    }
    dot.classList.toggle('on', k.x >= 0 && !end);
    if (k.x >= 0) {                                    // between two moments the finger moves evenly
      const p = n && n.x >= 0 ? Math.min((s.at - k.t) / (n.t - k.t), 1) : 0, scale = glass.clientWidth / 320;
      dot.style.transform = `translate(${(k.x + ((n ? n.x : k.x) - k.x) * p) * scale}px, ${(k.y + ((n ? n.y : k.y) - k.y) * p) * scale}px)`;
    }
    back.classList.toggle('usb', k.step >= 4);
    glass.classList.toggle('end', end);
    if (k.line !== s.line) {
      s.line = k.line;
      document.querySelectorAll('.how li.walk').forEach((li, j) => li.classList.toggle('on', j === k.line));
      document.querySelectorAll('.pip[data-n]').forEach((p, j) => p.classList.toggle('on', j === k.line));
      el('cap').innerHTML = WALK_LINES[k.line];
    }
  }
  function frame(now) {
    if (!s.playing) return;
    s.at += Math.min(now - s.last, 100);
    s.last = now;
    if (s.at > length + END) s.at = 0;
    paint();
    s.raf = requestAnimationFrame(frame);
  }
  function play(on) {
    s.playing = on;
    el('pp').textContent = on ? 'Pause' : 'Play';
    cancelAnimationFrame(s.raf);
    if (on) { s.last = performance.now(); s.raf = requestAnimationFrame(frame); }
  }
  function seek(line) { s.at = Math.max(starts[line] - 250, 0); s.picture = -1; paint(); }

  /** Start playing. The five lines must be on the page as `.how li.walk`. */
  function start() {
    const glass = el('glass'), back = glass.parentNode;
    if (!sheet) { sheet = new Image(); sheet.src = 'img/walk.png?v=95beac94'; }
    document.querySelectorAll('.how li.walk').forEach((li, n) => li.onclick = () => seek(n));
    el('pips').innerHTML = WALK_LINES.map((_, n) => `<button class="pip" data-n="${n}" aria-label="Step ${n + 1}">${n + 1}</button>`).join('')
      + '<button class="pip ctl" id="pp">Pause</button>';
    document.querySelectorAll('.pip[data-n]').forEach((p, n) => p.onclick = () => seek(n));
    el('pp').onclick = () => play(!s.playing);
    if (matchMedia('(max-width:1020px)').matches) {    // there the flash is at the top of the page: bring it to the step
      document.querySelector('.how').before(back);
      back.classList.add('inline');
    }
    glass.classList.add('walk');
    back.classList.add('walking');
    s.at = 0; s.line = s.picture = -1; s.on = true;
    const begin = () => { if (s.on) { paint(); play(!matchMedia('(prefers-reduced-motion:reduce)').matches); } };
    if (sheet.complete) begin(); else sheet.onload = begin;
  }
  function stop() {
    if (!s.on) return;
    const glass = el('glass'), back = glass.parentNode;
    cancelAnimationFrame(s.raf);
    s.playing = s.on = false;
    glass.classList.remove('walk', 'end');
    back.classList.remove('walking', 'usb', 'inline');
    el('dot').classList.remove('on');
    document.querySelector('.flash').prepend(back);
    document.querySelector('.tab[aria-selected=true]').click();          // the caption and picture of the chosen tab again
  }
  return { start, stop, seek, play, state: s, get length() { return length; }, starts };
})();
