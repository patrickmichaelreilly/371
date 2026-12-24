// Sound. Plays a performance with Web Audio while the score follows, and holds single chords.

import { follow, keepInView } from './score.js';

let context, quiet, run, drone;

// iOS needs two things before it lets Web Audio be heard, both inside a touch: the context made and resumed, and an audio element
// playing, without which the ring switch silences everything.
const SILENCE = 'data:audio/wav;base64,UklGRjQAAABXQVZFZm10IBAAAAABAAEAgD4AAAB9AAACABAAZGF0YRAAAAAAAAAAAAAAAAAAAAAAAAAA';

function unlock() {
  context ??= new (window.AudioContext ?? window.webkitAudioContext)();
  if (context.state !== 'running') context.resume();
  if (!quiet) {
    const audio = new Audio(SILENCE);
    audio.setAttribute('playsinline', '');
    audio.loop = true;
    audio.play().then(() => { quiet = audio; }).catch(() => {});
  }
}

export function init() {
  document.addEventListener('pointerdown', unlock, true);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && context && context.state !== 'running') context.resume(); });
}

function output(level) {
  const gain = new GainNode(context, { gain: level });
  gain.connect(new BiquadFilterNode(context, { type: 'lowpass', frequency: 2400 })).connect(context.destination);
  return gain;
}

const hertz = midi => 440 * 2 ** ((midi - 69) / 12);

/* ---------- holding a chord ---------- */

export function startChord(pitches) {
  stopChord();
  unlock();
  const out = output(0), tones = [];
  for (const midi of pitches)
    for (const [times, type, level] of [[1, 'triangle', 0.55], [2, 'sine', 0.22]]) {
      const tone = new OscillatorNode(context, { type, frequency: hertz(midi) * times });
      tone.connect(new GainNode(context, { gain: level / pitches.length })).connect(out);
      tone.start();
      tones.push(tone);
    }
  out.gain.linearRampToValueAtTime(0.9, context.currentTime + 0.04);
  drone = { out, tones };
}

export function stopChord() {
  if (!drone) return;
  const { out, tones } = drone, now = context.currentTime;
  drone = null;
  out.gain.cancelScheduledValues(now);
  out.gain.setValueAtTime(out.gain.value, now);
  out.gain.linearRampToValueAtTime(0, now + 0.12);
  for (const tone of tones) tone.stop(now + 0.15);
}

/* ---------- playing ---------- */

/** Plays from a time in quarters, at a tempo in quarters a minute. `ended` runs when it finishes, not when it is stopped. */
export function play(json, from, tempo, ended) {
  stop();
  stopChord();
  unlock();
  const { sounds, knots, end } = JSON.parse(json);
  run = { sounds, knots, end, ended, out: output(0.9), next: sounds.findIndex(s => s.start >= from - 1e-6), marked: new Map(), mark: 0, knot: 0,
    anchor: from, since: context.currentTime + 0.06, quarter: 60 / tempo };
  if (run.next < 0) run.next = sounds.length;
  run.mark = run.next;
  // Notes are handed to the audio clock a little ahead of time, so that the page being busy is not heard.
  run.timer = setInterval(schedule, 25);
  schedule();
  run.frame = requestAnimationFrame(show);
}

const now = () => run.anchor + (context.currentTime - run.since) / run.quarter;

export function setTempo(tempo) {
  if (!run) return;
  run.anchor = now();
  run.since = context.currentTime;
  run.quarter = 60 / tempo;
}

function schedule() {
  const time = context.currentTime;
  for (; run.next < run.sounds.length; run.next++) {
    const s = run.sounds[run.next], at = run.since + (s.start - run.anchor) * run.quarter;
    if (at > time + 0.12) break;
    if (s.midi > 0 && at > time - 0.03) sing(s.midi, Math.max(at, time), s.length * run.quarter);
  }
  if (now() > run.end + 1) {
    const { ended } = run;
    stop();
    ended();
  }
}

function sing(midi, at, length) {
  const release = Math.max(0.05, Math.min(0.12, length * 0.25));
  for (const [times, type, level] of [[1, 'triangle', 0.16], [2, 'sine', 0.06]]) {
    const tone = new OscillatorNode(context, { type, frequency: hertz(midi) * times }), gain = new GainNode(context, { gain: 0 });
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(level, at + 0.015);
    gain.gain.setValueAtTime(level, Math.max(at + 0.015, at + length - release));
    gain.gain.linearRampToValueAtTime(0.0001, at + length);
    tone.connect(gain).connect(run.out);
    tone.start(at);
    tone.stop(at + length + 0.05);
  }
}

function show() {
  if (!run) return;
  const at = now(), { sounds, knots, marked } = run;
  if (knots.length > 0) {
    while (run.knot + 2 < knots.length && knots[run.knot + 1].time <= at) run.knot++;
    const a = knots[run.knot], b = knots[Math.min(run.knot + 1, knots.length - 1)];
    const part = b.time > a.time ? Math.max(0, Math.min(1, (at - a.time) / (b.time - a.time))) : 0;
    follow(a.chord + (b.chord - a.chord) * part);
  } else {
    for (; run.mark < sounds.length && sounds[run.mark].start <= at; run.mark++) {
      const s = sounds[run.mark];
      if (s.start + s.length > at) marked.set(s.id, s.start + s.length);
    }
    // Looked up each time, since the score may have been drawn again meanwhile.
    for (const [id, until] of marked) {
      document.getElementById(id)?.classList.toggle('playing', until > at);
      if (until <= at) marked.delete(id);
    }
    const [first] = marked.keys();
    if (first) keepInView(first);
  }
  run.frame = requestAnimationFrame(show);
}

export function stop() {
  if (!run) return;
  const { timer, frame, out, marked } = run, time = context.currentTime;
  run = null;
  clearInterval(timer);
  cancelAnimationFrame(frame);
  for (const id of marked.keys()) document.getElementById(id)?.classList.remove('playing');
  out.gain.setValueAtTime(out.gain.value, time);
  out.gain.linearRampToValueAtTime(0, time + 0.08);
  setTimeout(() => out.disconnect(), 200);
}
