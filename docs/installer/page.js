// The installer page: six steps from "which flash" to "done". patch.js changes the file, send.js writes it.
'use strict';

const GODOX_FILES = 'https://www.godox.com/Downloads/';
const CAPS = ['Power, aperture and distance in M. Set two; the flash gives the third. The white frame is where the dial is.',
  'The other layout, a table: five apertures at a glance, with what goes with each.',
  'Hold SET or swipe up for the settings: film speed, steps, compensation, layout, screen, touch, meters or feet, and what to show on a film camera with TTL contacts.',
  'A light screen for the sun.'];
const POS = [[-21, -21], [-522, -21], [-21, -300], [-522, -300]], POS_S = [[-14, -14], [-348, -14], [-14, -200], [-348, -200]];
// what differs between the two flashes: the key that is held for update mode, Godox's page, and when the screen is up
const IT30 = { key: 'MENU', page: 'https://www.godox.com/product-e/iT30Pro.html#download', picture: '', secs: 20,
  when: '<b>Only in M, with nothing on the shoe that talks to the flash.</b> That is a film camera, or the flash in your hand.', after: 'On the flash, in M with nothing on the shoe' };
const IT32 = { key: 'SET', page: 'https://www.godox.com/product-e/iT32-X5.html#download', picture: 'it32', secs: 30,
  when: '<b>Only in M, with the X5 foot on and no camera that talks to it.</b> That is a film camera, or the flash in your hand. Without the X5 it shows Godox\'s own screen.', after: 'On the flash, in M with the X5 on' };
const IT32R = { ...IT32, page: 'https://www.godox.com/product-e/iT32R.html#download', untested: true };
const KIND = () => S.model === 'iT32' ? IT32 : S.model === 'iT32R' ? IT32R : IT30;
const updateMode = () => `<li>Switch the flash off.</li><li>Hold <kbd>${KIND().key}</kbd> on the flash while you plug it into your computer. Its screen should say <b>Upgrade</b>.</li>`;

const $ = id => document.getElementById(id), order = ['model', 'get', 'file', 'patch', 'connect', 'install'];
const S = { at: 0, model: null, image: null, back: false, io: null, id: null, busy: false, g3: false };   // g3: finish with Godox's updater
let usb = 'hid' in navigator;
const single = k => k.startsWith('iT32');                  // one firmware for every camera system, so no letter
const called = k => single(k) ? k : 'iT30Pro ' + k, described = k => single(k) ? k : `${called(k)} (${PATCHES[k].system})`;
const M = () => PATCHES[S.model], bin = () => M().name + '.bin', num = n => n.toLocaleString('en-US');
const saveName = () => S.back ? bin() : `${M().name}_analog_v${PATCH_VERSION}.bin`;
// Text that comes from a file, from the flash or from the browser is shown as text, never read as HTML.
const esc = t => String(t).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const msg = (title, text, info) => `<div class="msg${info ? ' info' : ''}"><b>${title}</b>${text}</div>`;

function show() {
  document.querySelectorAll('.step').forEach((li, i) => { li.className = 'step ' + (i < S.at ? 'done' : i === S.at ? 'now' : 'wait'); });
}
async function go(name) {
  if (S.busy) return;
  if (S.io && name !== 'install') { try { await S.io.close(); } catch (e) { } S.io = null; }
  S.at = order.indexOf(name);
  if (S.at < 4) $('h-connect').textContent = usb ? 'Put the flash in update mode and connect' : 'Save the file';
  show();
  enter(name);
}

// before the steps: say so if this browser or device cannot install
const mobile = !!(navigator.userAgentData && navigator.userAgentData.mobile) || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)
  || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent));        // an iPad calls itself a Mac
let linux = onLinux(navigator.userAgent) && !mobile;            // nobody else sees a word about Linux
// on GitHub Pages the address says where the source is
const pages = location.hostname.match(/^([\w-]+)\.github\.io$/), repo = location.pathname.split('/')[1];
const SOURCE = pages && repo ? `https://github.com/${pages[1]}/${repo}` : 'https://github.com/Rotor-Pro/it30pro-analog';
function notice() {
  const text = mobile
    ? ['This needs a computer.', 'A phone or tablet cannot reach the flash over USB. Open this page on a Mac or PC, in Chrome or Edge.']
    : usb ? null
    : ['This browser cannot install to the flash.', 'It has no access to USB devices. Open this page in <b>Chrome or Edge</b> on your computer.'];
  $('where').innerHTML = (text ? `<div class="where"><div><b class="t">${text[0]}</b><p>${text[1]}</p></div><button class="btn" id="copy">Copy the link</button></div>` : '')
    + (linux ? `<p class="term"><b>Rather use a terminal?</b> Two small Python scripts make the patched <code>.bin</code> from Godox's file and write it to the flash, without this page. <a href="${SOURCE}#from-a-terminal" target="_blank" rel="noopener">How to do it</a></p>` : '');
  $('steps').classList.toggle('dim', !!text);                  // nothing below works here, so it is not offered
  $('steps').inert = !!text;
  if (text) $('copy').onclick = async () => {
    try { await navigator.clipboard.writeText(location.href); $('copy').textContent = 'Link copied'; }
    catch (e) { $('copy').outerHTML = `<code>${esc(location.href)}</code>`; }
  };
}
notice();

// 1 · which flash
const button = k => `<button class="model" data-k="${k}"><b>${called(k)}</b><span>${PATCHES[k].system}</span></button>`;
$('models').innerHTML = Object.keys(PATCHES).filter(k => !single(k)).map(button).join('');
$('models-it32').innerHTML = Object.keys(PATCHES).filter(single).map(button).join('');
$('models').onclick = $('models-it32').onclick = e => { const b = e.target.closest('.model'); if (b) choose(b.dataset.k); };
function choose(letter) {
  S.model = letter;
  $('when').innerHTML = KIND().when;
  $('glass').className = 'glass ' + KIND().picture;
  $('r-model').innerHTML = `${called(letter)}${single(letter) ? '' : ' · ' + M().system} · firmware ${M().version} <button class="change" data-to="model">change</button>`;
  $('r-get').innerHTML = `<code>${M().zip}</code> is coming from godox.com. It will be in your downloads.`;
  $('want-bin').textContent = M().zip;
  $('file-help').innerHTML = `Nothing in your downloads? <a href="${GODOX_FILES + M().zip}" target="_blank" rel="noopener">Download it again</a>, or get it from <a href="${KIND().page}" target="_blank" rel="noopener">Godox's page</a>.`;
  $('file-msg').innerHTML = '';
  download(GODOX_FILES + M().zip);
  go('file');
}
/** Have the browser fetch a file of Godox's into the downloads. In a frame, so that this page stays whatever comes back. */
function download(url) {
  const old = $('fetcher');
  if (old) old.remove();
  const frame = document.createElement('iframe');
  frame.id = 'fetcher'; frame.hidden = true; frame.src = url;
  document.body.append(frame);
}
document.addEventListener('click', e => { const c = e.target.closest('.change'); if (c && c.dataset.to) go(c.dataset.to); });

// 3 · the file, and 4 · the patch
$('pick').onclick = e => { e.preventDefault(); $('file').click(); };
$('drop').onclick = e => { if (e.target.id !== 'pick') $('file').click(); };
$('file').onchange = () => { if ($('file').files[0]) take($('file').files[0]); $('file').value = ''; };
['dragenter', 'dragover'].forEach(n => $('drop').addEventListener(n, e => { e.preventDefault(); $('drop').classList.add('over'); }));
['dragleave', 'drop'].forEach(n => $('drop').addEventListener(n, e => { e.preventDefault(); $('drop').classList.remove('over'); }));
$('drop').addEventListener('drop', e => { if (e.dataTransfer.files[0]) take(e.dataTransfer.files[0]); });
window.addEventListener('dragover', e => e.preventDefault());
window.addEventListener('drop', e => e.preventDefault());

async function take(file) {
  let bytes = new Uint8Array(await file.arrayBuffer()), name = file.name, is = look(bytes);
  const back = $('back').checked, want = `<code>${M().zip}</code>`;
  if (is.kind === 'zip') {                             // Godox's archive: take the firmware out of it
    let inside = [];
    try { inside = await unzip(bytes); } catch (e) { }
    const known = inside.find(f => look(f.bytes).letter) || inside[0];
    if (!known) { $('file-msg').innerHTML = msg('There is no firmware file in this archive.', `Drop ${want} as it came from Godox.`); return; }
    bytes = known.bytes; name = known.name; is = look(bytes);
  }
  const other = is.letter && is.letter !== S.model ? is.letter : null;
  let stop = null;
  if (other) stop = msg(`This is the firmware for the ${described(other)}.`,
    `You chose the ${called(S.model)}. Drop ${want}, or change the model in step 1.`);
  else if (is.kind === 'patched' && back) stop = msg('This file has the new screen in it.', `To go back, drop ${want} as it came from Godox.`);
  else if (is.kind === 'changed') stop = msg('This file has another version of the new screen in it.', `Use ${want} as it came from Godox.`);
  else if (is.kind === 'godox') stop = msg('This is not a firmware this page knows.',
    `It says it is <code>${esc(is.name)}</code>. It may be a newer version from Godox. The patch has to be adapted to it first; nothing was changed.`);
  else if (is.kind === 'other' || is.kind === 'zip') stop = msg('This is not Godox\'s firmware file.', `Drop ${want} from your downloads. Nothing was changed.`);
  if (stop) { $('file-msg').innerHTML = stop; return; }

  S.back = back;
  try {
    S.image = is.kind === 'stock' && !back ? applyPatch(bytes, S.model) : bytes;
  } catch (e) {
    $('file-msg').innerHTML = msg('The new screen could not be added.', `${esc(e.message)}. Nothing was changed. Please report this with the name of your browser.`);
    return;
  }
  $('file-msg').innerHTML = '';
  const again = ' <button class="change" data-to="file">another file</button>';
  if (is.kind === 'patched') {
    $('r-file').innerHTML = `<code>${esc(name)}</code> already has the new screen in it.` + again;
    $('r-patch').textContent = `Nothing to add. This is the build that was tested${KIND().untested ? ' in the emulator' : ''}.`;
  } else {
    $('r-file').innerHTML = `<code>${esc(name)}</code> is Godox's original, unchanged.` + again;
    const n = back ? 0 : countChanged(bytes, S.image);
    $('r-patch').textContent = back ? 'Nothing added. This is Godox\'s original, as you downloaded it.'
      : `${num(n)} bytes added or changed; the other ${num(bytes.length - n)} are Godox's, untouched. The result is the build that was tested${KIND().untested ? ' in the emulator' : ''}.`;
  }
  $('h-patch').textContent = back ? 'Leave it as it is' : 'Add the new screen to it';
  go('connect');
}

function save() {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([S.image], { type: 'application/octet-stream' }));
  a.download = saveName();
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

// 5 · connect (or, where the browser has no USB, save the file)
function enter(name) {
  if (name === 'connect') {
    S.g3 = !usb;
    $('h-connect').textContent = usb ? 'Put the flash in update mode and connect' : S.back ? 'Use Godox\'s updater' : 'Save the file';
    $('b-connect').innerHTML = usb ? `${linux ? LINUX_BOX : ''}
      <ol class="how">${updateMode()}<li>Press Connect here and pick <b>Godox_IAP</b> in the list your browser shows.</li></ol>
      <div id="dev-msg"></div>
      <div class="row"><button class="btn" id="do-connect">Connect</button>${S.back ? '' : '<button class="btn plain" id="save">Save the patched file instead</button>'}</div>` : `
      ${msg('This browser cannot talk to USB devices.', 'Open this page in Chrome or Edge on a computer to install from here. Or ' + (S.back ? 'install the file you downloaded' : 'save the file and install it') + ' with Godox\'s updater, G3.', true)}
      <div class="row"><button class="btn" id="save">${S.back ? 'Go on with G3' : `Save <span style="font-family:var(--mono);font-size:14px">${saveName()}</span>`}</button></div>`;
    if ($('copy-cmd')) $('copy-cmd').onclick = async () => {
      try { await navigator.clipboard.writeText(LINUX_COMMAND); $('copy-cmd').textContent = 'Copied'; }
      catch (e) { getSelection().selectAllChildren($('cmd')); $('copy-cmd').textContent = 'Selected: press Ctrl+C'; }
    };
    if ($('do-connect')) $('do-connect').onclick = connect;
    if ($('save')) $('save').onclick = () => {
      if (!S.back) save();
      S.g3 = true;
      $('h-connect').textContent = S.back ? 'Use Godox\'s updater' : 'Save the file';
      $('r-connect').textContent = S.back ? 'With Godox\'s updater.' : 'Saved to your downloads.';
      go('install');
    };
  }
  if (name === 'install') {
    $('b-install').innerHTML = (KIND().untested && !S.back ? UNTESTED : '') + (!S.g3 ? `
      <p>Leave the cable in until this says done. It takes about ${KIND().secs} seconds.</p>
      <div id="run"><div class="row"><button class="btn" id="do-install">Install on the flash</button></div></div>` : `
      <ol class="how"><li>Open Godox's updater, G3. If it is in Chinese, switch it to English.</li>${updateMode()}
      <li>Press <b>Local File</b> and choose ${S.back ? 'the file you downloaded' : 'the file you saved'}.</li><li>Press <b>Update</b> and leave the cable in until it says the update succeeded.</li></ol>
      <div class="row"><button class="btn" id="g3-done">It says it succeeded</button></div>`);
    if ($('do-install')) $('do-install').onclick = install;
    if ($('g3-done')) $('g3-done').onclick = () => finished();
  }
}

// step 5 on Linux, above the way into update mode
const LINUX_BOX = `<div class="msg info linux"><b>On Linux, do this once</b>Linux does not let programs open USB devices like this one. Run this in a terminal to allow it for the flash in update mode:
  <pre id="cmd">${esc(LINUX_COMMAND)}</pre><div class="row"><button class="btn plain" id="copy-cmd">Copy the command</button></div>
  <p>It asks for your password because it adds a system rule: <code>${LINUX_FILE}</code>. Delete that file to undo it. Use Chrome or Edge from a .deb or .rpm package; Snap and Flatpak versions may block USB devices all the same.</p></div>`;

// step 6 on the round head
const UNTESTED = msg('Nobody has tried this on a real iT32R yet.', `It has only run in an emulator. If the flash does not start, install Godox's file again: hold <kbd>SET</kbd> while plugging it in. The distances are unproven too, so check them with a digital camera before you trust them. Please <a href="${SOURCE}/issues" target="_blank" rel="noopener">tell us</a> how it went.`);

const notFound = () => 'Is Godox\'s own updater open? Close it: it keeps the flash to itself. Was the flash off, and did you hold ' + KIND().key + ' while plugging it in? If the list stays empty, the cable may only charge: try one you use for data. On a USB-C port, Godox says to go through an adapter or hub.';

async function connect() {
  $('dev-msg').innerHTML = '';
  let io = null, id = null;
  try {
    io = await g3Connect();
    if (!io) { $('dev-msg').innerHTML = msg('No flash in update mode found.', notFound()); return; }
    id = await g3Identify(io);
  } catch (e) {
    if (io) try { await io.close(); } catch (x) { }
    $('dev-msg').innerHTML = msg('The flash could not be opened.', `${esc(String(e.message || e).replace(/\.$/, ''))}. ${linux ? 'On Linux this usually means that the command above has not been run. Run it, then press Connect again.'
      : 'If Godox\'s updater is open, close it, then press Connect again.'}`);
    return;
  }
  const name = readTrailer(S.image).name;
  if (!g3Fits(name, id)) {
    try { await io.close(); } catch (x) { }
    $('dev-msg').innerHTML = id
      ? msg(`The flash says it is an ${esc(id)}.`, `The file is for the ${called(S.model)}. Nothing was sent. Go back to step 1 and choose your flash.`)
      : msg('The flash does not say which model it is.', 'Nothing was sent. This page only installs where it can check the model' + (S.back ? '.' : '; save the file and use Godox\'s updater instead.'));
    return;
  }
  S.io = io; S.id = id;
  $('r-connect').textContent = `The flash says it is an ${id}. That matches the file.`;
  go('install');
}

// 6 · install
async function install() {
  $('run').innerHTML = `<div class="bar"><i id="fill"></i></div><div class="phase" id="phase" aria-live="polite"></div>`;
  S.busy = true;
  let result = null, error = null;
  try {
    result = await g3Send(S.io, S.image, (phase, done, blocks) => {
      const p = phase === 'write' ? 8 + Math.floor(92 * done / blocks) : phase === 'erase' ? 4 : 0;
      $('fill').style.width = p + '%';
      $('phase').textContent = (phase === 'write' ? 'Writing' : phase === 'erase' ? 'Clearing the old firmware' : 'Starting') + ' · ' + p + ' %';
    });
  } catch (e) { error = e; }
  S.busy = false;
  try { await S.io.close(); } catch (e) { }
  S.io = null;
  if (!error) { finished(result); return; }
  $('run').innerHTML = (error.erased
    ? msg(`The transfer stopped at ${8 + Math.floor(92 * error.done / error.blocks)} %.`, `The flash will not start like this, but it can be written again. Unplug it, hold <kbd>${KIND().key}</kbd> while you plug it in again, and connect again. (${esc(error.message)})`)
    : msg('The flash did not start the update.', `Nothing on it was changed. Unplug it, hold <kbd>${KIND().key}</kbd> while you plug it in again, and connect again. (${esc(error.message)})`))
    + '<div class="row"><button class="btn" id="again">Connect again</button></div>';
  $('again').onclick = () => go('connect');
}
window.addEventListener('beforeunload', e => { if (S.busy) { e.preventDefault(); e.returnValue = ''; } });

function finished(result) {
  S.at = 6;
  show();
  const v = M().version, odd = result && result.odd.length;
  // the flash cannot be read back: its answers are all there is to go by
  if (odd) {
    const one = g3OneAnswer(result), line = `${esc(S.id)} · ${g3Said(result)}`;
    const report = `<p>Please <a href="${SOURCE}/issues" target="_blank" rel="noopener">report</a> this line, and how it went: <code>${line}</code></p>`;
    // one and the same answer to every block is this flash's way of saying yes, or of saying no: only the flash shows which
    $('r-install').innerHTML = (one
      ? msg('Everything was sent. Look at the flash to see whether it worked.',
        `Your flash answered every block with <code>${one}</code>. The flash this page was tried on answers <code>${g3Code(G3.WRITTEN)}</code>, so the page cannot tell whether that is a yes. Unplug the flash and switch it on. `
        + (S.back ? 'If it starts, it is as Godox made it.' : `If Menu → Device Info shows <code>X${v.slice(1)}</code>, it is installed.`)
        + ` If it does not start${S.back ? '' : `, or still shows <code>${v}</code>`}, hold <kbd>${KIND().key}</kbd> while you plug it in again and install ${S.back ? 'the file you downloaded' : 'the saved file'} with Godox's updater, G3.${report}`)
      : msg('Everything was sent, but it may not have worked.',
        `The flash answered ${odd} of ${result.blocks + 1} steps in a way this page does not know. Install once more before you use it: unplug it, and hold <kbd>${KIND().key}</kbd> while you plug it in again.${report}`))
      + `<div class="row"><button class="change" data-to="connect">Connect again</button>${one && !S.back ? '<button class="change" id="keep">Save the patched file</button>' : ''}</div>`;
    if ($('keep')) $('keep').onclick = save;
    return;
  }
  $('r-install').innerHTML = S.back
    ? `Done. Unplug the flash and switch it on. It is as Godox made it; Device Info shows <code>${v}</code>.`
    : `${result ? 'Done: the flash confirmed every part. Unplug it' : 'Done. Unplug the flash'} and switch it on. Menu → Device Info now shows <code>X${v.slice(1)}</code> instead of <code>${v}</code>.
    <div class="after"><h3>${KIND().after}</h3><ul><li><b>SET</b> moves the selection: power, aperture, distance.</li><li><b>The dial</b> changes what is selected.</li><li><b>Hold SET</b>, or swipe up, for film speed and the other settings.</li></ul><p class="small" style="margin:10px 0 0">There is one more thing on it. Not every film stops at ISO 6400.</p></div>`;
}

// the flash's screen beside the steps
document.querySelectorAll('.tab').forEach(t => t.onclick = () => {
  const i = +t.dataset.i, p = (matchMedia('(max-width:1020px)').matches ? POS_S : POS)[i];
  document.querySelectorAll('.tab').forEach(x => x.setAttribute('aria-selected', x === t));
  $('glass').style.backgroundPosition = p[0] + 'px ' + p[1] + 'px';
  $('cap').textContent = CAPS[i];
});
$('cap').textContent = CAPS[0];

$('source').href = SOURCE;
$('source').hidden = false;

show();
