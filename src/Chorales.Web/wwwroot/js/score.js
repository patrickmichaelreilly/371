// The score on the page: engraving, where its notes are, the playhead, and touch.

import createVerovioModule from './verovio/verovio-module.js';
import { VerovioToolkit } from './verovio/verovio.js';

const LEFT = 24;      // the staff's left padding in a chorale, as in app.css
const AFTER = 240;    // room to scroll past the end
const $ = id => document.getElementById(id);

let toolkit;
let paged = false;        // a solo movement, in pages, rather than a chorale on one line
let chosen = [];          // the note each blank hangs from
let ratios = [];          // the middle of each of those, as a fraction of the staff's height
let aspect = 1, height = 300;
let stretch = 1;          // how much wider the staff is shown than it was drawn, while a gesture lasts
let pointing = -1;        // where the cursor stands: a chord, or part of the way to the next; -1 for nowhere

export async function init() {
  toolkit ??= new VerovioToolkit(await createVerovioModule());
}

/* ---------- a chorale, on one line ---------- */

const line = (linear, nonLinear) => ({
  breaks: 'none', adjustPageHeight: true, adjustPageWidth: true, pageWidth: 60000, scale: 42,
  footer: 'none', header: 'none', spacingLinear: linear, spacingNonLinear: nonLinear,
});

/** Draws a chorale and gives its notes. `align` must follow, to say which of them the blanks hang from. */
export function openChorale(xml, linear, nonLinear) {
  paged = false;
  pointing = -1;
  chosen = ratios = [];
  toolkit.setOptions(line(linear, nonLinear));
  if (!toolkit.loadData(xml)) throw new Error('the score could not be read');
  held = null;
  $('staff').style.transform = '';
  $('staff').innerHTML = toolkit.renderToSVG(1);
  $('scroller').scrollTo(0, 0);
  return notes();
}

export function align(ids) {
  chosen = ids;
  measure();
}

/** Draws the open chorale again with other spacing. Its notes keep their ids. */
export function respace(linear, nonLinear) {
  toolkit.setOptions(line(linear, nonLinear));
  toolkit.redoLayout();
  $('staff').innerHTML = toolkit.renderToSVG(1);
  $('staff').style.transform = '';   // measured as drawn, not as `widen` showed it
  measure();
}

// Only a note's head says where it is: the box around the whole note takes in its words, and the head's place inside the SVG is its left edge.
const headOf = id => $(id)?.querySelector('.notehead')?.getBoundingClientRect();

function measure() {
  const svg = $('staff').querySelector('svg');
  const box = svg.getBoundingClientRect();
  aspect = box.width / box.height;
  ratios = chosen.map(id => {
    const head = headOf(id);
    return (head.left + head.width / 2 - box.left) / box.height;
  });
}

/** The note each tied note continues, by id. The engraver's timeline does not say. */
function ties(mei) {
  const from = {};
  for (const [tie] of mei.matchAll(/<tie [^>]*>/g)) {
    const [, start] = tie.match(/startid="#([^"]+)"/) ?? [], [, end] = tie.match(/endid="#([^"]+)"/) ?? [];
    if (start && end) from[end] = start;
  }
  return from;
}

function notes(tied = {}) {
  const start = new Map(), end = new Map();
  for (const moment of toolkit.renderToTimemap()) {
    for (const id of moment.on ?? []) start.set(id, moment.qstamp);
    for (const id of moment.off ?? []) end.set(id, moment.qstamp);
  }
  const found = [];
  for (const [id, at] of start) {
    const head = headOf(id);
    if (head) found.push({ id, start: at, end: end.get(id) ?? at, midi: toolkit.getMIDIValuesForElement(id)?.pitch ?? 0, x: head.left, tied: tied[id] });
  }
  return JSON.stringify(found);
}

/** The height of the window, and of the area the score scrolls in. */
export const room = () => [innerHeight, $('scroller').clientHeight];

/** Sets the staff's height, keeps in place whatever `hold` took hold of, and says how far along the staff each blank's note is. */
export function setHeight(pixels) {
  height = pixels;
  $('staff').style.transform = '';
  $('content').style.setProperty('--staff', `${pixels}px`);
  setStretch(1, 1);
  settle();
  return ratios.map(r => r * height);
}

/** Brings the open piece's line to the middle of the list. */
export const showInList = () => document.querySelector('#contents .here')?.scrollIntoView({ block: 'center' });

export const blankWidths = () => [...document.querySelectorAll('.blank .what')].map(e => e.offsetWidth);

/**
 * Shows the staff wider than it was drawn, blanks and all, holding the music in view in place. Drawing takes too long to follow a
 * finger on the slider, so this stands in until the finger pauses.
 */
export function widen(k) {
  if (!held) holdView();
  $('staff').style.transformOrigin = `${LEFT}px 8px`;
  $('staff').style.transform = `scaleX(${k})`;
  setStretch(k, 1);
  settle(true);
}

function setStretch(across, down) {
  stretch = across;
  const content = $('content').style;
  content.setProperty('--across', across);
  content.setProperty('--down', down);
  content.width = paged ? '' : `${LEFT + aspect * height * across + AFTER}px`;
  drawCursor();
}

/* ---------- finding places along the staff ---------- */

const along = i => ratios[i] * height * stretch + LEFT;

/** How far along the content a chord is; a fraction is part of the way to the next. */
function place(chord) {
  const i = Math.max(0, Math.min(ratios.length - 1, Math.floor(chord)));
  return i + 1 < ratios.length ? along(i) + (along(i + 1) - along(i)) * (chord - i) : along(i);
}

function chordAt(x) {
  let i = 0;
  while (i + 2 < ratios.length && along(i + 1) <= x) i++;
  return i + 1 < ratios.length ? i + (x - along(i)) / (along(i + 1) - along(i)) : 0;
}

let held = null;

/** Takes hold of the music at a point across the window, so that it stays there when the staff changes size. */
function hold(screenX) {
  if (ratios.length === 0) return;
  held = { chord: chordAt(screenX - $('content').getBoundingClientRect().left), screenX };
}

/** Takes hold of the chord the cursor is on, if it can be seen, or else of whatever is in the middle. */
function holdView() {
  if (ratios.length === 0) return;
  const view = $('scroller').getBoundingClientRect();
  const x = pointing < 0 ? -1 : place(pointing) + $('content').getBoundingClientRect().left;
  hold(x > view.left && x < view.right ? x : view.left + view.width / 2);
}

function settle(keep = false) {
  if (!held) return;
  const scroller = $('scroller');
  // Before the first chord and after the last there is no music to hold, so the nearest one stands in.
  const chord = Math.max(0, Math.min(ratios.length - 1, held.chord));
  scroller.scrollLeft = place(chord) - (held.screenX - scroller.getBoundingClientRect().left);
  if (!keep) held = null;
}

/* ---------- cursor and playhead ---------- */

function drawCursor() {
  const cursor = $('cursor');
  if (!cursor) return;
  cursor.style.display = paged || pointing < 0 || ratios.length === 0 ? 'none' : 'block';
  if (cursor.style.display === 'block') cursor.style.left = `${place(pointing)}px`;
}

/** Stands the cursor at a chord, or takes it away with -1. */
export function point(chord) {
  pointing = chord;
  drawCursor();
}

/** Brings a chord to the middle, and its blank into view if it is below the edge. */
export function centre(chord) {
  const scroller = $('scroller'), view = scroller.getBoundingClientRect();
  const blank = document.querySelectorAll('.blank .what')[chord]?.getBoundingClientRect();
  const below = blank ? Math.max(0, blank.bottom + 6 - view.bottom) : 0;
  scroller.scrollTo({ left: place(chord) - scroller.clientWidth / 2, top: below && scroller.scrollTop + below, behavior: 'smooth' });
}

let touching = false;

/** Follows the music while it plays, unless a finger is on the score. */
export function follow(chord) {
  point(chord);
  const scroller = $('scroller');
  if (!touching) scroller.scrollLeft = place(chord) - scroller.clientWidth * 0.38;
}

/* ---------- a solo movement, in pages ---------- */

function pages(linear, nonLinear, zoom) {
  const width = Math.min(Math.max(300, $('scroller').clientWidth - 20), 1100);
  // A narrower page has fewer notes across the same width, so everything on it is larger.
  const staff = Math.min(48, Math.max(21, width / 17));
  return {
    breaks: 'auto', adjustPageHeight: true, adjustPageWidth: false, scale: 100, footer: 'none', header: 'none',
    pageWidth: Math.max(500, Math.round(127 * width / staff / zoom)), spacingLinear: linear, spacingNonLinear: nonLinear,
  };
}

function drawPages() {
  let all = '';
  for (let page = 1; page <= toolkit.getPageCount(); page++) all += toolkit.renderToSVG(page);
  $('staff').innerHTML = all;
}

/** Draws a movement and gives its notes. */
export function openSolo(mei, linear, nonLinear, zoom) {
  paged = true;
  pointing = -1;
  chosen = ratios = [];
  held = null;
  $('staff').style.transform = '';
  setStretch(1, 1);
  toolkit.setOptions(pages(linear, nonLinear, zoom));
  if (!toolkit.loadData(mei)) throw new Error('the score could not be read');
  drawPages();
  $('scroller').scrollTo(0, 0);
  return notes(ties(mei));
}

/** Draws the open movement again with other spacing or size, with the same note at the top. */
export function repage(linear, nonLinear, zoom) {
  const scroller = $('scroller'), top = scroller.getBoundingClientRect().top;
  $('staff').style.transform = '';
  const first = [...$('staff').querySelectorAll('g.note')].find(n => n.getBoundingClientRect().top >= top);
  const id = first?.id, was = first?.getBoundingClientRect().top;
  toolkit.setOptions(pages(linear, nonLinear, zoom));
  toolkit.redoLayout();
  drawPages();
  const now = id && $(id);
  if (now && scroller.scrollTop > 0) scroller.scrollTop += now.getBoundingClientRect().top - was;
}

export function keepInView(id) {
  const note = $(id)?.getBoundingClientRect(), scroller = $('scroller'), view = scroller.getBoundingClientRect();
  if (!note || touching) return;
  const margin = view.height * 0.18;
  if (note.top - view.top < margin) scroller.scrollTop += note.top - view.top - margin;
  else if (view.bottom - note.bottom < margin) scroller.scrollTop += margin - (view.bottom - note.bottom);
}

/* ---------- touch ---------- */

const MIN = 0.5, MAX = 3;

/**
 * Starts listening to the score. `tapped` and `pressed` are given a chord's number, `released` ends a press; `noteTapped` is given
 * a note's id in a solo movement; `zoomed` a new size; `resized` is called when the window changes.
 */
export function listen(tapped, pressed, released, noteTapped, zoomed, resized) {
  const scroller = $('scroller'), fingers = new Map();
  let zoom = 1, pinch = null, press = null;

  const show = (k, x, y) => {
    const staff = $('staff');
    if (paged) {
      const box = $('content').getBoundingClientRect(), left = x - box.left - staff.offsetLeft, top = y - box.top - staff.offsetTop;
      staff.style.transformOrigin = '0 0';
      staff.style.transform = `translate(${(1 - k) * left}px, ${(1 - k) * top}px) scale(${k})`;
    } else {
      staff.style.transformOrigin = `${LEFT}px 8px`;
      staff.style.transform = `scale(${k})`;
      setStretch(k, k);
      held = pinch.held && { ...pinch.held, screenX: x };
      settle(true);
    }
  };
  const start = x => {
    zoom = +scroller.dataset.zoom;
    if (!paged) hold(x);
    pinch = { from: zoom, held };
  };
  const change = (to, x, y) => {
    zoom = Math.min(MAX, Math.max(MIN, to));
    show(zoom / pinch.from, x, y);
  };
  const finish = () => {
    pinch = null;
    zoomed(zoom);
  };

  const spread = () => {
    const [a, b] = [...fingers.values()];
    return { apart: Math.hypot(a.x - b.x, a.y - b.y) || 1, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
  };

  scroller.addEventListener('pointerdown', e => {
    touching = true;
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (fingers.size === 2) {
      letGo(false);
      const s = spread();
      start(s.x);
      pinch.apart = s.apart;
    } else if (fingers.size === 1) begin(e);
  });
  addEventListener('pointermove', e => {
    if (!fingers.has(e.pointerId)) return;
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (press && (Math.abs(e.clientX - press.x) > 12 || Math.abs(e.clientY - press.y) > 12)) letGo(false);
    if (!pinch?.apart || fingers.size < 2) return;
    const s = spread();
    change(pinch.from * s.apart / pinch.apart, s.x, s.y);
  });
  const lift = tap => e => {
    if (!fingers.delete(e.pointerId)) return;
    touching = fingers.size > 0;
    if (pinch?.apart && fingers.size < 2) finish();
    letGo(tap);
  };
  addEventListener('pointerup', lift(true));
  addEventListener('pointercancel', lift(false));

  // A tap goes to the nearest blank, so that small and crowded ones are as easy to reach as any. Holding one sounds its chord.
  function begin(e) {
    const chord = paged ? null : nearest(e.clientX, e.clientY);
    const note = paged ? e.target.closest?.('g.note')?.id : null;
    if (chord === null && !note) return;
    press = { x: e.clientX, y: e.clientY, chord, note, sounding: false };
    if (chord !== null) press.timer = setTimeout(() => { press.sounding = true; pressed(chord); }, 300);
  }
  function letGo(tap) {
    if (!press) return;
    const { timer, sounding, chord, note } = press;
    press = null;
    clearTimeout(timer);
    if (sounding) released();
    else if (tap && note) noteTapped(note);
    else if (tap) tapped(chord);
  }

  // iOS zooms the page on a pinch whatever the viewport says, unless its own gesture events are refused.
  for (const type of ['gesturestart', 'gesturechange', 'gestureend']) scroller.addEventListener(type, e => e.preventDefault(), { passive: false });

  // With a mouse: Ctrl or Cmd and the wheel, which is also how a trackpad's pinch arrives.
  let pause;
  scroller.addEventListener('wheel', e => {
    if (!(e.ctrlKey || e.metaKey) || matchMedia('(pointer: coarse)').matches) return;
    e.preventDefault();
    if (!pinch) start(e.clientX);
    change(zoom * (e.deltaY < 0 ? 1.12 : 1 / 1.12), e.clientX, e.clientY);
    clearTimeout(pause);
    pause = setTimeout(finish, 220);
  }, { passive: false });

  addEventListener('resize', () => { holdView(); resized(); });
}

function nearest(x, y) {
  let best = null, least = 24;
  document.querySelectorAll('.blank .what').forEach((blank, i) => {
    const b = blank.getBoundingClientRect();
    const away = Math.hypot(Math.max(b.left - x, 0, x - b.right), Math.max(b.top - y, 0, y - b.bottom));
    // Between two that are equally near, the one whose middle is nearer.
    const distance = away + Math.abs((b.left + b.right) / 2 - x) / 1000;
    if (distance < least) [best, least] = [i, distance];
  });
  return best;
}
