"""Kitty Dash - Google App Engine demo
An interactive Flask game deployed on Google App Engine (Standard, Python 3.14).
A kitty runs down the street dodging obstacles: move with the arrow keys (or WASD),
jump with Space, and hear a "meow" every time the kitty gets hit.

Routes:
  /            -> the game page (HTML + CSS + JavaScript canvas game)
  /api/info    -> JSON with App Engine runtime details (service, version, instance)
  /api/scores  -> GET top-5 leaderboard / POST a new score
  /api/health  -> simple health check
"""
import os
import re
import threading
from datetime import datetime, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)

# In-memory leaderboard (resets when the instance restarts - fine for a demo).
SCORES = []
LOCK = threading.Lock()
NAME_RE = re.compile(r"^[A-Za-z0-9 _-]{1,12}$")


@app.route("/api/info")
def info():
    """Return details that prove the app is running on App Engine."""
    return jsonify(
        project=os.environ.get("GOOGLE_CLOUD_PROJECT", "local-dev"),
        service=os.environ.get("GAE_SERVICE", "local"),
        version=os.environ.get("GAE_VERSION", "dev"),
        runtime=os.environ.get("GAE_RUNTIME", "python3 (local)"),
        instance=os.environ.get("GAE_INSTANCE", "localhost")[:10],
        server_time=datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
    )


@app.route("/api/scores", methods=["GET", "POST"])
def scores():
    """GET: top 5 scores. POST {name, score}: save a score."""
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        try:
            score = int(data.get("score", -1))
        except (TypeError, ValueError):
            score = -1
        if not NAME_RE.match(name) or not 0 <= score <= 1000000:
            return jsonify(error="Name must be 1-12 letters/numbers; score 0-1000000"), 400
        with LOCK:
            SCORES.append({"name": name, "score": score})
            SCORES.sort(key=lambda s: s["score"], reverse=True)
            del SCORES[20:]
    with LOCK:
        return jsonify(SCORES[:5])


@app.route("/api/health")
def health():
    return jsonify(status="ok", game="kitty-dash")


@app.route("/favicon.ico")
def favicon():
    return "", 204


@app.route("/")
def home():
    return PAGE


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kitty Dash | Google App Engine Demo</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: "Segoe UI", Roboto, Arial, sans-serif; color: #3d2c2e; min-height: 100vh;
         background: radial-gradient(circle at 20% 0%, #ffe1ec 0%, #fbd3e9 35%, #c9b6ff 100%); }
  header { text-align: center; padding: 18px 12px 6px; }
  h1 { font-size: 2.4rem; color: #7b2cbf; letter-spacing: 1px; text-shadow: 0 3px 0 #fff;
       animation: bounce-in .9s cubic-bezier(.2,1.6,.4,1); }
  @keyframes bounce-in { from { transform: translateY(-40px) scale(.6); opacity: 0; } to { transform: none; opacity: 1; } }
  .sub { opacity: .85; margin-top: 2px; }
  .badges { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-top: 10px; }
  .badge { background: rgba(255,255,255,.75); padding: 5px 12px; border-radius: 20px; font-size: .8rem;
           animation: fade-up .6s both; }
  .badge b { color: #7b2cbf; }
  @keyframes fade-up { from { transform: translateY(10px); opacity: 0; } to { transform: none; opacity: 1; } }
  main { display: grid; grid-template-columns: 1fr 260px; gap: 16px; max-width: 1180px; margin: 10px auto; padding: 0 14px 24px; }
  @media (max-width: 900px) { main { grid-template-columns: 1fr; } }
  .stage { position: relative; border-radius: 18px; overflow: hidden; box-shadow: 0 12px 30px rgba(80,30,120,.25);
           border: 3px solid #fff; background: #000; }
  .stage.shake { animation: shake .35s; }
  @keyframes shake { 20% { transform: translate(-7px,2px); } 40% { transform: translate(7px,-2px); } 60% { transform: translate(-4px,1px); } 80% { transform: translate(4px,0); } }
  canvas { display: block; width: 100%; height: auto; }
  .hud { position: absolute; top: 0; left: 0; right: 0; display: flex; justify-content: space-between; align-items: center;
         padding: 8px 14px; font-weight: 800; color: #fff; background: rgba(60,20,90,.55); font-size: 1rem; }
  .hud .lives { letter-spacing: 2px; color: #ff8fab; }
  .overlay { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center;
             gap: 12px; background: rgba(60,20,90,.6); color: #fff; text-align: center; padding: 20px; }
  .overlay h2 { font-size: 2rem; animation: bounce-in .6s cubic-bezier(.2,1.6,.4,1); }
  .overlay p { max-width: 520px; line-height: 1.5; }
  .keys { display: inline-block; background: #fff; color: #3d2c2e; border-radius: 6px; padding: 1px 7px; font-weight: 700; margin: 0 2px; }
  button { border: 0; border-radius: 26px; padding: 11px 26px; font-size: 1rem; font-weight: 800; cursor: pointer;
           background: #ff8fab; color: #fff; box-shadow: 0 4px 0 #d45d7d; transition: transform .1s; }
  button:hover { transform: translateY(-2px); } button:active { transform: translateY(2px); box-shadow: none; }
  button.alt { background: #fff; color: #7b2cbf; box-shadow: 0 4px 0 #c9b6ff; }
  input { padding: 10px 14px; border-radius: 20px; border: 0; font-size: 1rem; width: 190px; text-align: center; }
  .touch { display: none; justify-content: space-between; gap: 10px; margin-top: 10px; }
  .touch .pad { display: grid; grid-template-columns: repeat(3, 56px); grid-template-rows: repeat(2, 48px); gap: 6px; }
  .touch button { padding: 0; border-radius: 12px; font-size: 1.3rem; }
  @media (hover: none) { .touch { display: flex; } }
  .panel { background: rgba(255,255,255,.92); border-radius: 18px; padding: 16px; box-shadow: 0 12px 30px rgba(80,30,120,.18); }
  .panel h3 { color: #7b2cbf; margin: 4px 0 8px; }
  .panel ol { padding-left: 22px; } .panel li { padding: 5px 0; border-bottom: 1px solid #f1e6ff; animation: fade-up .4s both; }
  .panel li span { float: right; font-weight: 800; color: #d45d7d; }
  .rules { font-size: .86rem; line-height: 1.65; }
  .chip { display: inline-block; width: 12px; height: 12px; border-radius: 3px; vertical-align: middle; margin-right: 5px; }
  footer { text-align: center; font-size: .8rem; color: #5a3d7a; padding-bottom: 14px; }

  /* ===== MOBILE LAYOUT FIX ===== */
  .mob { display: none; } .rotate { display: none; }
  @media (max-width: 760px) and (orientation: portrait) { .rotate { display: inline; } }
  .overlay { overflow-y: auto; }                       /* never cut text off - scroll instead */
  canvas, .touch button { touch-action: none; -webkit-user-select: none; user-select: none; }
  @media (hover: none), (pointer: coarse) { .desk { display: none; } .mob { display: block; } .touch { display: flex; } }
  @media (max-width: 760px) {
    header { padding: 10px 8px 4px; }
    h1 { font-size: clamp(1.6rem, 8vw, 2.4rem); }
    .sub { font-size: .8rem; }
    .badges { gap: 5px; }
    .badge { font-size: .68rem; padding: 3px 8px; }
    main { padding: 0 6px 16px; gap: 10px; }
    .stage { border-radius: 12px; border-width: 2px; }
    .hud { font-size: .72rem; padding: 4px 8px; }
    .hud .lives { letter-spacing: 0; }
    .overlay { position: relative; inset: auto; padding: 14px 12px; gap: 8px; }  /* panel BELOW the game, not on top */
    .overlay h2 { font-size: 1.25rem; }
    .overlay p { font-size: .85rem; line-height: 1.45; }
    .desk { display: none; } .mob { display: block; }
    button { padding: 9px 18px; font-size: .9rem; }
    input { width: 160px; }
    .touch { display: flex; }
    .touch .pad { grid-template-columns: repeat(3, 52px); grid-template-rows: repeat(2, 46px); }
  }
  @media (max-height: 520px) and (orientation: landscape) {   /* phones held sideways */
    header { padding: 4px; } .sub, .badges { display: none; } h1 { font-size: 1.4rem; }
    .overlay { padding: 8px; gap: 6px; } .overlay h2 { font-size: 1.15rem; } .overlay p { font-size: .8rem; line-height: 1.35; }
    button { padding: 7px 16px; font-size: .85rem; }
    .desk { display: none; } .mob { display: block; }
    .touch { display: flex; position: fixed; left: 10px; right: 10px; bottom: 8px; margin: 0; z-index: 20; pointer-events: none; }
    .touch button { pointer-events: auto; opacity: .8; }               /* controls float over the screen corners */
  }
</style>
</head>
<body>
<header>
  <h1>Kitty Dash</h1>
  <p class="sub">An interactive Flask game deployed on Google App Engine</p>
  <div class="badges" id="badges"><span class="badge">Connecting to App Engine&hellip;</span></div>
</header>
<main>
  <section>
    <div class="stage" id="stage">
      <canvas id="game" width="900" height="500"></canvas>
      <div class="hud"><span>Score: <span id="score">0</span></span><span class="lives" id="lives"></span><span>Speed: <span id="speed">1.0</span>x</span></div>
      <div class="overlay" id="start">
        <h2>Help the kitty get home!</h2>
        <p class="desk">Move with <span class="keys">&larr;</span><span class="keys">&uarr;</span><span class="keys">&darr;</span><span class="keys">&rarr;</span> or <span class="keys">W A S D</span>, jump with <span class="keys">Space</span>, pause with <span class="keys">P</span>.
           Jump over small things, dodge big things, and stay on the ground when birds fly by. Cars, horses and motorcycles flash a <b>!</b> warning first.
           Grab fish for bonus points. The kitty has 9 lives &ndash; and yowls every time it crashes!</p>
        <p class="mob">Use the arrow pad below to move and <b>JUMP</b> to hop (or tap the game). Jump over small things, dodge big ones, and stay low when birds fly by. Grab fish for +50!<br><small class="rotate">Tip: turn your phone sideways for a bigger view.</small></p>
        <div><button id="play">Start Game</button> <button class="alt" id="mute">Sound: On</button></div>
      </div>
    </div>
    <div class="touch">
      <div class="pad">
        <span></span><button data-k="up">&uarr;</button><span></span>
        <button data-k="left">&larr;</button><button data-k="down">&darr;</button><button data-k="right">&rarr;</button>
      </div>
      <button data-k="jump" style="width:110px;height:102px">JUMP</button>
    </div>
  </section>
  <aside class="panel">
    <h3>Leaderboard</h3>
    <ol id="board"><li>No scores yet</li></ol>
    <h3>How to pass</h3>
    <div class="rules">
      <p><span class="chip" style="background:#52b788"></span><b>Jump over:</b> puddles, rocks, cucumbers, yarn, squirrels, other cats</p>
      <p><span class="chip" style="background:#e5383b"></span><b>Move away from:</b> cars, motorcycles, bicycles, people, trees, dogs, horses, robot vacuums</p>
      <p><span class="chip" style="background:#3a86ff"></span><b>Stay low for:</b> birds (don't jump into them)</p>
      <p><span class="chip" style="background:#ffb703"></span><b>Collect:</b> fish = +50</p>
      <p>New obstacles join as you survive longer: squirrels, cats &amp; birds after 8 s, bikes, people &amp; trees after 12 s, dogs after 18 s, horses &amp; motorcycles after 25 s, cars after 30 s.</p>
    </div>
  </aside>
</main>
<footer>Flask + Gunicorn &middot; App Engine Standard (python314) &middot; Leaderboard served by /api/scores</footer>

<script>
// ================== EASY-TO-EDIT SETTINGS ==================
const CONFIG = {
  lives: 9,            // number of lives (cats have 9!)
  startSpeed: 4,       // how fast obstacles move at the start
  speedUpRate: 0.0012, // how quickly the game speeds up
  maxSpeed: 12,        // top speed
  spawnEvery: 70,      // frames between obstacles at the start (lower = harder)
  moveSpeed: 5,        // kitty movement speed
  jumpPower: 11,       // jump strength
  gravity: 0.6,        // how fast the kitty falls back down
  kittyColor: "#f4a261", // fur color
  stripeColor: "#d9822b",
  meowPitch: 1.0,      // 0.8 = deeper meow, 1.3 = squeakier meow
  fishChance: 0.18,    // chance that a spawn is a fish treat
};
// ===========================================================

const $ = (id) => document.getElementById(id);
const cv = $("game"), ctx = cv.getContext("2d");
const W = cv.width, H = cv.height, TOP = 190, BOTTOM = H - 20; // walkable street area
let state = "menu", frame = 0, score = 0, lives = CONFIG.lives, speed = CONFIG.startSpeed;
let obstacles = [], particles = [], floats = [], keys = {}, muted = false, invincible = 0, spawnTimer = 0;
const kitty = { x: 160, y: 340, z: 0, vz: 0, face: 1, blink: 0, hurt: 0 };

// ---------- Sound: realistic synthesized meows with the Web Audio API ----------
// A cat's voice is built like a human one: a buzzing "voice box" (many harmonics),
// shaped by the mouth into vowels (formant filters). A meow glides "m-i-a-o-w":
// the mouth opens (nasal "m"), the pitch rises and falls, and the vowel changes.
let audio = null;
function ac() { return (audio = audio || new (window.AudioContext || window.webkitAudioContext)()); }

let _voiceWave = null, _noise = null;
function voiceWave(a) {                       // glottal-like source: rich harmonics that fall off with frequency
  if (_voiceWave && _voiceWave.ctx === a) return _voiceWave.w;
  const n = 40, re = new Float32Array(n), im = new Float32Array(n);
  for (let i = 1; i < n; i++) im[i] = Math.pow(i, -1.15) * (i % 2 ? 1 : 0.85);
  _voiceWave = { ctx: a, w: a.createPeriodicWave(re, im) };
  return _voiceWave.w;
}
function noiseBuffer(a) {
  if (_noise && _noise.ctx === a) return _noise.b;
  const b = a.createBuffer(1, a.sampleRate, a.sampleRate), d = b.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  _noise = { ctx: a, b };
  return b;
}

// kind: "hurt" (startled yowl after a crash), "sad" (long game-over meow), "happy" (short chirpy mew)
function catVoice(a, dest, t, kind = "hurt", pitch = 1) {
  const P = {
    hurt:  { dur: 0.62, f: [560, 980, 900, 520], growl: 0.45, breath: 0.05, vol: 0.9 },
    sad:   { dur: 1.15, f: [430, 700, 640, 330], growl: 0.12, breath: 0.035, vol: 0.8 },
    happy: { dur: 0.32, f: [620, 900, 860, 640], growl: 0.0,  breath: 0.02, vol: 0.5 },
  }[kind];
  const d = P.dur, f = P.f.map((x) => x * pitch * (0.94 + Math.random() * 0.12));
  // 1) voice source with natural pitch glide, vibrato and jitter
  const src = a.createOscillator(); src.setPeriodicWave(voiceWave(a));
  src.frequency.setValueAtTime(f[0], t);
  src.frequency.exponentialRampToValueAtTime(f[1], t + d * 0.28);
  src.frequency.exponentialRampToValueAtTime(f[2], t + d * 0.55);
  src.frequency.exponentialRampToValueAtTime(f[3], t + d);
  const vib = a.createOscillator(), vibG = a.createGain();
  vib.frequency.value = 5.5 + Math.random(); vibG.gain.value = 28;           // cents
  vib.connect(vibG); vibG.connect(src.detune);
  const jit = a.createBufferSource(), jitF = a.createBiquadFilter(), jitG = a.createGain();
  jit.buffer = noiseBuffer(a); jit.loop = true; jitF.type = "lowpass"; jitF.frequency.value = 40; jitG.gain.value = 120;
  jit.connect(jitF); jitF.connect(jitG); jitG.connect(src.detune);
  // 2) mouth: three formant filters gliding m -> i -> a -> o -> w
  const mouth = a.createGain(); mouth.gain.value = 1;
  const formants = [
    { f: [350, 650, 1000, 750, 450], q: 7, g: 1.0 },
    { f: [1300, 2300, 1700, 1100, 800], q: 9, g: 0.7 },
    { f: [2600, 3300, 3000, 2700, 2500], q: 11, g: 0.35 },
  ];
  formants.forEach((fm) => {
    const bp = a.createBiquadFilter(), g = a.createGain();
    bp.type = "bandpass"; bp.Q.value = fm.q; g.gain.value = fm.g;
    fm.f.forEach((v, i) => bp.frequency.linearRampToValueAtTime(v, t + d * [0, 0.18, 0.45, 0.75, 1][i]));
    src.connect(bp); bp.connect(g); g.connect(mouth);
  });
  // 3) nasal "m" at the start: lips closed (dark), then open, then close again for "w"
  const lips = a.createBiquadFilter(); lips.type = "lowpass"; lips.Q.value = 0.7;
  lips.frequency.setValueAtTime(700, t);
  lips.frequency.exponentialRampToValueAtTime(7000, t + 0.09);
  lips.frequency.setValueAtTime(7000, t + d * 0.7);
  lips.frequency.exponentialRampToValueAtTime(1400, t + d);
  mouth.connect(lips);
  // 4) breath noise through the same mouth shape
  const br = a.createBufferSource(), brF = a.createBiquadFilter(), brG = a.createGain();
  br.buffer = noiseBuffer(a); br.loop = true; brF.type = "bandpass"; brF.frequency.value = 2800; brF.Q.value = 0.8;
  brG.gain.value = P.breath; br.connect(brF); brF.connect(brG); brG.connect(lips);
  // 5) volume envelope + growl roughness (fast tremble when startled)
  const env = a.createGain(), rough = a.createGain();
  env.gain.setValueAtTime(0.0001, t);
  env.gain.exponentialRampToValueAtTime(P.vol, t + 0.07);
  env.gain.setValueAtTime(P.vol, t + d * 0.6);
  env.gain.exponentialRampToValueAtTime(0.0001, t + d);
  rough.gain.value = 1 - P.growl / 2;
  if (P.growl > 0) {
    const g = a.createOscillator(), gG = a.createGain();
    g.frequency.value = 32; gG.gain.value = P.growl / 2; g.connect(gG); gG.connect(rough.gain);
    g.start(t); g.stop(t + d + 0.05);
  }
  lips.connect(rough); rough.connect(env); env.connect(dest);
  [src, vib, jit, br].forEach((n) => { n.start(t); n.stop(t + d + 0.05); });
}

function crashThud(a, dest, t, heavy) {        // body hitting something: low thump + scuff
  const o = a.createOscillator(), g = a.createGain();
  o.type = "sine"; o.frequency.setValueAtTime(heavy ? 120 : 180, t); o.frequency.exponentialRampToValueAtTime(40, t + 0.2);
  g.gain.setValueAtTime(heavy ? 0.9 : 0.6, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.22);
  o.connect(g); g.connect(dest); o.start(t); o.stop(t + 0.25);
  const n = a.createBufferSource(), f = a.createBiquadFilter(), ng = a.createGain();
  n.buffer = noiseBuffer(a); f.type = "lowpass"; f.frequency.value = heavy ? 900 : 1600;
  ng.gain.setValueAtTime(heavy ? 0.5 : 0.3, t); ng.gain.exponentialRampToValueAtTime(0.0001, t + 0.15);
  n.connect(f); f.connect(ng); ng.connect(dest); n.start(t); n.stop(t + 0.16);
}
function honk(a, dest, t) {                    // car / motorcycle horn
  [415, 523].forEach((fr) => {
    const o = a.createOscillator(), g = a.createGain(); o.type = "square"; o.frequency.value = fr;
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.08, t + 0.02);
    g.gain.setValueAtTime(0.08, t + 0.22); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.3);
    o.connect(g); g.connect(dest); o.start(t); o.stop(t + 0.32);
  });
}

function master() {                            // gentle compressor so sounds are loud but never distort
  const a = ac();
  if (!a._master) { const c = a.createDynamicsCompressor(); c.threshold.value = -14; c.ratio.value = 4; c.connect(a.destination); a._master = c; }
  return a._master;
}
function crashSound(type) {                    // called when the kitty is hit
  if (muted) return;
  const a = ac(), t = a.currentTime + 0.01, heavy = ["car", "motorcycle", "horse", "tree", "rock", "vacuum"].includes(type);
  if (type === "car" || type === "motorcycle") honk(a, master(), t);
  crashThud(a, master(), t, heavy);
  catVoice(a, master(), t + 0.08, "hurt", CONFIG.meowPitch);
}
function meow(kind = "hurt") { if (!muted) catVoice(ac(), master(), ac().currentTime + 0.01, kind, CONFIG.meowPitch); }
function chirp(f) {  // small sound for jumping / fish
  if (muted) return;
  const a = ac(), t = a.currentTime, o = a.createOscillator(), g = a.createGain();
  o.type = "sine"; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(f * 2, t + 0.12);
  g.gain.setValueAtTime(0.12, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.15);
  o.connect(g); g.connect(master()); o.start(t); o.stop(t + 0.16);
}

// ---------- Input ----------
const KEYMAP = { ArrowLeft: "left", a: "left", A: "left", ArrowRight: "right", d: "right", D: "right",
  ArrowUp: "up", w: "up", W: "up", ArrowDown: "down", s: "down", S: "down", " ": "jump" };
addEventListener("keydown", (e) => {
  if (KEYMAP[e.key]) { keys[KEYMAP[e.key]] = true; e.preventDefault(); }
  if ((e.key === "p" || e.key === "P") && (state === "play" || state === "pause")) state = state === "play" ? "pause" : "play";
});
addEventListener("keyup", (e) => { if (KEYMAP[e.key]) keys[KEYMAP[e.key]] = false; });
document.querySelectorAll(".touch button").forEach((b) => {
  const k = b.dataset.k;
  b.addEventListener("pointerdown", (e) => { keys[k] = true; e.preventDefault(); });
  ["pointerup", "pointerleave", "pointercancel"].forEach((ev) => b.addEventListener(ev, () => { keys[k] = false; }));
});

// ---------- Obstacles ----------
// w/d = footprint on the street, h = how high the kitty must jump to clear it (999 = can't jump it),
// air = flies above the street (stay on the ground to pass under it), fast = speed multiplier,
// from = seconds before it starts appearing.
const TYPES = {
  puddle:     { w: 90,  d: 34, h: 6,   color: "#4ea8de", from: 0 },
  rock:       { w: 50,  d: 30, h: 28,  color: "#8d99ae", from: 0 },
  cucumber:   { w: 70,  d: 22, h: 24,  color: "#52b788", from: 0 },
  yarn:       { w: 38,  d: 30, h: 34,  color: "#e5383b", from: 0,  fast: 1.6 },
  squirrel:   { w: 40,  d: 24, h: 34,  color: "#bc6c25", from: 8,  fast: 1.3 },
  cat:        { w: 60,  d: 28, h: 60,  color: "#495057", from: 8 },
  bird:       { w: 50,  d: 30, h: 0,   color: "#3a86ff", from: 8,  fast: 1.4, air: true },
  bicycle:    { w: 80,  d: 30, h: 999, color: "#2a9d8f", from: 12, fast: 1.3 },
  person:     { w: 36,  d: 28, h: 999, color: "#6a4c93", from: 12, fast: 0.9 },
  tree:       { w: 70,  d: 34, h: 999, color: "#2d6a4f", from: 12 },
  dog:        { w: 80,  d: 34, h: 999, color: "#9c6644", from: 18 },
  vacuum:     { w: 70,  d: 60, h: 999, color: "#6c757d", from: 18 },
  horse:      { w: 120, d: 40, h: 999, color: "#7f5539", from: 25, fast: 1.4 },
  motorcycle: { w: 100, d: 30, h: 999, color: "#d62828", from: 25, fast: 1.9 },
  car:        { w: 150, d: 60, h: 999, color: "#ff006e", from: 30, fast: 1.5 },
  fish:       { w: 40,  d: 24, h: 0,   color: "#ffb703", from: 0,  bonus: true },
};
const CAR_COLORS = ["#ff006e", "#3a86ff", "#ffbe0b", "#8338ec", "#06d6a0", "#f77f00"];
function spawn() {
  let type = "fish";
  if (Math.random() >= CONFIG.fishChance) {
    const secs = frame / 60, pool = Object.keys(TYPES).filter((k) => k !== "fish" && TYPES[k].from <= secs);
    type = pool[Math.floor(Math.random() * pool.length)];
  }
  const t = TYPES[type], y = TOP + 30 + Math.random() * (BOTTOM - TOP - 40);
  const o = { type, ...t, x: W + 80, y, seed: Math.random() * 6, passed: false };
  if (o.fast >= 1.4) o.x = W + 80 + speed * o.fast * 45;       // fast things get a 45-frame "!" warning
  if (type === "car") o.color = CAR_COLORS[Math.floor(Math.random() * CAR_COLORS.length)];
  if (type === "person") { o.vy = (y < (TOP + BOTTOM) / 2 ? 1 : -1) * 1.2; o.shirt = CAR_COLORS[Math.floor(Math.random() * 6)]; }
  if (type === "cat") o.color = ["#495057", "#1b1b1e", "#f8f9fa", "#adb5bd"][Math.floor(Math.random() * 4)];
  obstacles.push(o);
}
function moveObstacle(o, k) {
  o.x -= speed * (o.fast || 1);
  if (o.type === "dog") o.y += Math.sign(k.y - o.y) * 0.6;                 // dogs follow the kitty a little
  if (o.type === "squirrel") o.y += Math.sin(frame / 8 + o.seed) * 3;      // squirrels zig-zag
  if (o.type === "person") { o.y += o.vy; if (o.y < TOP + 30 || o.y > BOTTOM) o.vy *= -1; } // people cross the street
  if (o.type === "cat") o.y += Math.sin(frame / 30 + o.seed) * 0.8;        // other cats wander
  o.y = Math.max(TOP + 25, Math.min(BOTTOM, o.y));
}
function collides(o, k) {
  const hitX = Math.abs(o.x - k.x) < (o.w / 2 + 22), hitY = Math.abs(o.y - k.y) < (o.d / 2 + 10);
  if (!hitX || !hitY) return false;
  if (o.air) return k.z > 25;           // birds: only a jumping kitty bumps into them
  return k.z < o.h;                     // ground things: hit unless the kitty jumps high enough
}

// ---------- Drawing helpers ----------
function drawBackground() {
  const sky = ctx.createLinearGradient(0, 0, 0, TOP);
  sky.addColorStop(0, "#a9def9"); sky.addColorStop(1, "#e4c1f9");
  ctx.fillStyle = sky; ctx.fillRect(0, 0, W, TOP);
  ctx.fillStyle = "#fff3b0"; ctx.beginPath(); ctx.arc(780, 70, 32, 0, 7); ctx.fill();            // sun
  for (let i = 0; i < 6; i++) {                                                                // houses (parallax)
    const x = ((i * 190 - frame * speed * 0.3) % 1140 + 1140) % 1140 - 120;
    ctx.fillStyle = ["#ffafcc", "#cdb4db", "#bde0fe", "#ffc8dd", "#a2d2ff", "#f1c0e8"][i];
    ctx.fillRect(x, TOP - 80, 110, 80);
    ctx.fillStyle = "#6d597a"; ctx.beginPath(); ctx.moveTo(x - 8, TOP - 80); ctx.lineTo(x + 55, TOP - 125); ctx.lineTo(x + 118, TOP - 80); ctx.fill();
    ctx.fillStyle = "#fff"; ctx.fillRect(x + 20, TOP - 60, 22, 22); ctx.fillRect(x + 66, TOP - 60, 22, 22);
  }
  ctx.fillStyle = "#b5838d"; ctx.fillRect(0, TOP - 6, W, 10);                                  // sidewalk edge
  ctx.fillStyle = "#6d6875"; ctx.fillRect(0, TOP + 4, W, H - TOP);                              // street
  ctx.fillStyle = "#f8edeb";                                                                    // lane dashes
  for (let lane = 1; lane < 3; lane++) {
    const y = TOP + 4 + lane * (H - TOP) / 3;
    for (let x = -(frame * speed % 80); x < W; x += 80) ctx.fillRect(x, y, 44, 4);
  }
}

function legsWalk(xs, top, len, color, phase, width = 6) {   // animated legs for people & animals
  ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineCap = "round";
  xs.forEach((x, i) => {
    const s = Math.sin(frame / 4 + phase + i * Math.PI) * 8;
    ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x + s, top + len); ctx.stroke();
  });
}
function wheel(x, y, r, spin) {
  ctx.fillStyle = "#212529"; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
  ctx.fillStyle = "#adb5bd"; ctx.beginPath(); ctx.arc(x, y, r * 0.45, 0, 7); ctx.fill();
  ctx.strokeStyle = "#495057"; ctx.lineWidth = 2;
  for (let i = 0; i < 3; i++) { const a = spin + i * 2.1; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(a) * r * 0.45, y + Math.sin(a) * r * 0.45); ctx.stroke(); }
}
function thinWheel(x, y, r, spin) {
  ctx.strokeStyle = "#212529"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.stroke();
  ctx.lineWidth = 1; for (let i = 0; i < 4; i++) { const a = spin + i * 0.8; ctx.beginPath(); ctx.moveTo(x - Math.cos(a) * r, y - Math.sin(a) * r); ctx.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); ctx.stroke(); }
}
function rider(x, y, shirt, helmet) {        // seated person, facing left
  ctx.fillStyle = shirt; ctx.fillRect(x - 6, y - 26, 14, 26);
  ctx.fillStyle = helmet || "#f1c27d"; ctx.beginPath(); ctx.arc(x, y - 34, 9, 0, 7); ctx.fill();
  if (helmet) { ctx.fillStyle = "#adb5bd"; ctx.fillRect(x - 10, y - 36, 7, 5); }
  ctx.strokeStyle = shirt; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(x - 2, y - 20); ctx.lineTo(x - 18, y - 12); ctx.stroke();
}

function drawObstacle(o) {
  ctx.save(); ctx.translate(o.x, o.y);
  const spin = -frame * 0.3 * (o.fast || 1), bob = Math.sin(frame / 5 + o.seed) * 3;
  ctx.fillStyle = "rgba(0,0,0,.25)"; ctx.beginPath(); ctx.ellipse(0, 4, o.w / 2, Math.max(6, o.d / 3), 0, 0, 7); ctx.fill();
  switch (o.type) {
    case "puddle":
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(0, 0, o.w / 2, o.d / 2, 0, 0, 7); ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,.6)"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.ellipse(-10, -3, 14 + Math.sin(frame / 8 + o.seed) * 4, 5, 0, 0, 7); ctx.stroke(); break;
    case "rock":
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.moveTo(-25, 0); ctx.lineTo(-18, -20); ctx.lineTo(-4, -28); ctx.lineTo(14, -24); ctx.lineTo(25, -8); ctx.lineTo(22, 0); ctx.fill();
      ctx.fillStyle = "#adb5bd"; ctx.beginPath(); ctx.moveTo(-12, -18); ctx.lineTo(-3, -24); ctx.lineTo(6, -20); ctx.fill(); break;
    case "cucumber":
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(0, -10, o.w / 2, 11, -0.1, 0, 7); ctx.fill();
      ctx.fillStyle = "#2d6a4f"; for (let i = -24; i <= 24; i += 12) { ctx.beginPath(); ctx.arc(i, -12, 2, 0, 7); ctx.fill(); } break;
    case "yarn": {
      const r = 17, a = frame * 0.25 + o.seed;
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.arc(0, -r, r, 0, 7); ctx.fill();
      ctx.strokeStyle = "#ffccd5"; ctx.lineWidth = 2;
      for (let i = 0; i < 3; i++) { ctx.beginPath(); ctx.arc(0, -r, r - 4 - i * 4, a + i, a + i + 2.4); ctx.stroke(); }
      ctx.beginPath(); ctx.moveTo(r, -r); ctx.quadraticCurveTo(r + 20, -4, r + 34, -8); ctx.stroke(); break;
    }
    case "squirrel":
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(0, -12 + bob, 13, 9, 0, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.arc(-12, -20 + bob, 7, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.moveTo(-14, -26 + bob); ctx.lineTo(-12, -33 + bob); ctx.lineTo(-9, -26 + bob); ctx.fill();
      ctx.strokeStyle = o.color; ctx.lineWidth = 11; ctx.lineCap = "round";                    // bushy tail
      ctx.beginPath(); ctx.moveTo(10, -10 + bob); ctx.quadraticCurveTo(30, -20, 18 + Math.sin(frame / 4) * 3, -38 + bob); ctx.stroke();
      ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(-15, -21 + bob, 1.6, 0, 7); ctx.fill(); break;
    case "cat": {                                                                               // another cat walking left
      ctx.scale(-0.75, 0.75);
      legsWalk([-16, -4, 12, 22], -18, 18, o.color, o.seed, 6);
      ctx.fillStyle = o.color; ctx.strokeStyle = o.color; ctx.lineWidth = 6; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(-26, -30); ctx.quadraticCurveTo(-46, -36, -42 + Math.sin(frame / 7) * 6, -60); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, -32, 30, 16, 0, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.arc(28, -50, 17, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.moveTo(16, -60); ctx.lineTo(19, -78); ctx.lineTo(28, -64); ctx.fill();
      ctx.beginPath(); ctx.moveTo(30, -65); ctx.lineTo(40, -79); ctx.lineTo(43, -60); ctx.fill();
      ctx.fillStyle = "#80ed99"; ctx.beginPath(); ctx.ellipse(25, -53, 3, 4, 0, 0, 7); ctx.ellipse(37, -53, 3, 4, 0, 0, 7); ctx.fill();
      break;
    }
    case "bird": {                                                                              // flies above the street
      const fy = -75 + Math.sin(frame / 10 + o.seed) * 6, flap = Math.sin(frame / 3) * 14;
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(0, fy, 16, 9, 0, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.arc(-14, fy - 4, 7, 0, 7); ctx.fill();
      ctx.fillStyle = "#ffbe0b"; ctx.beginPath(); ctx.moveTo(-21, fy - 4); ctx.lineTo(-29, fy - 2); ctx.lineTo(-21, fy); ctx.fill();
      ctx.strokeStyle = "#023e8a"; ctx.lineWidth = 5; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(-2, fy - 4); ctx.quadraticCurveTo(6, fy - 18 - flap, 18, fy - 8 - flap); ctx.stroke();
      ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(-16, fy - 5, 1.6, 0, 7); ctx.fill(); break;
    }
    case "bicycle":
      thinWheel(-26, -16, 16, spin); thinWheel(26, -16, 16, spin);
      ctx.strokeStyle = o.color; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(-26, -16); ctx.lineTo(-6, -40); ctx.lineTo(16, -40); ctx.lineTo(26, -16); ctx.moveTo(-6, -40); ctx.lineTo(4, -16); ctx.lineTo(26, -16); ctx.stroke();
      rider(4, -44, "#ffbe0b", "#ef233c");
      legsWalk([0], -44, 26, "#264653", 0, 5); break;
    case "person": {
      const sh = o.shirt;
      legsWalk([-5, 5], -30, 30, "#264653", o.seed, 6);
      ctx.fillStyle = sh; ctx.fillRect(-11, -62, 22, 34);
      ctx.strokeStyle = sh; ctx.lineWidth = 6; ctx.lineCap = "round";
      const sw = Math.sin(frame / 4 + o.seed) * 10;
      ctx.beginPath(); ctx.moveTo(-9, -58); ctx.lineTo(-13 + sw, -34); ctx.moveTo(9, -58); ctx.lineTo(13 - sw, -34); ctx.stroke();
      ctx.fillStyle = "#f1c27d"; ctx.beginPath(); ctx.arc(0, -72, 11, 0, 7); ctx.fill();
      ctx.fillStyle = "#3d2c2e"; ctx.beginPath(); ctx.arc(0, -76, 11, Math.PI, 0); ctx.fill(); break;
    }
    case "tree":
      ctx.fillStyle = "#7f4f24"; ctx.fillRect(-9, -60, 18, 60);
      ctx.fillStyle = o.color; [[-22, -78, 26], [20, -80, 26], [0, -104, 32], [0, -70, 24]].forEach(([x, y, r]) => { ctx.beginPath(); ctx.arc(x, y + Math.sin(frame / 30 + x) * 1.5, r, 0, 7); ctx.fill(); });
      ctx.fillStyle = "#40916c"; ctx.beginPath(); ctx.arc(-8, -100, 12, 0, 7); ctx.fill(); break;
    case "dog":
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(8, -38 + bob, 36, 22, 0, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.arc(-30, -60 + bob, 20, 0, 7); ctx.fill();
      ctx.fillStyle = "#7f5539"; ctx.beginPath(); ctx.ellipse(-42, -62 + bob, 8, 15, 0.4, 0, 7); ctx.fill();
      ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(-38, -64 + bob, 3, 0, 7); ctx.arc(-50, -56 + bob, 4, 0, 7); ctx.fill();
      ctx.fillStyle = o.color; for (const lx of [-16, 0, 18, 32]) ctx.fillRect(lx, -22 + bob, 8, 22 - bob);
      ctx.strokeStyle = o.color; ctx.lineWidth = 6; ctx.beginPath(); ctx.moveTo(42, -44 + bob); ctx.lineTo(56, -62 + Math.sin(frame / 2) * 6); ctx.stroke(); break;
    case "vacuum":
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(0, -12, o.w / 2, o.d / 2, 0, 0, 7); ctx.fill();
      ctx.fillStyle = "#adb5bd"; ctx.beginPath(); ctx.ellipse(0, -18, o.w / 2 - 10, o.d / 2 - 8, 0, 0, 7); ctx.fill();
      ctx.fillStyle = frame % 20 < 10 ? "#ff006e" : "#3a86ff"; ctx.beginPath(); ctx.arc(0, -20, 5, 0, 7); ctx.fill(); break;
    case "horse": {
      const g = Math.sin(frame / 3) * 10;                                                       // gallop
      legsWalk([-34, -22, 26, 38], -46, 46, o.color, 0, 8);
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(0, -62 + g * 0.2, 48, 22, 0, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.moveTo(-36, -72); ctx.lineTo(-54, -108); ctx.lineTo(-40, -114); ctx.lineTo(-24, -76); ctx.fill(); // neck
      ctx.beginPath(); ctx.ellipse(-60, -108, 18, 9, -0.4, 0, 7); ctx.fill();                   // head
      ctx.fillStyle = "#3d2c2e"; ctx.beginPath(); ctx.moveTo(-40, -114); ctx.lineTo(-26, -76); ctx.lineTo(-20, -80); ctx.lineTo(-34, -116); ctx.fill(); // mane
      ctx.strokeStyle = "#3d2c2e"; ctx.lineWidth = 7; ctx.beginPath(); ctx.moveTo(46, -66); ctx.quadraticCurveTo(64, -60 + g, 60, -36); ctx.stroke();
      ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(-62, -112, 2.5, 0, 7); ctx.fill(); break;
    }
    case "motorcycle":
      wheel(-36, -16, 16, spin); wheel(36, -16, 16, spin);
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.moveTo(-36, -24); ctx.lineTo(-20, -44); ctx.lineTo(24, -40); ctx.lineTo(40, -24); ctx.fill();
      ctx.strokeStyle = "#adb5bd"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-30, -44); ctx.lineTo(-38, -58); ctx.stroke();
      ctx.fillStyle = "#ffd60a"; ctx.beginPath(); ctx.arc(-42, -36, 5, 0, 7); ctx.fill();         // headlight
      rider(6, -44, "#1b263b", "#e63946"); break;
    case "car": {
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.roundRect(-75, -52, 150, 36, 10); ctx.fill();
      ctx.beginPath(); ctx.moveTo(-40, -52); ctx.lineTo(-24, -80); ctx.lineTo(36, -80); ctx.lineTo(54, -52); ctx.fill();
      ctx.fillStyle = "#caf0f8"; ctx.beginPath(); ctx.moveTo(-32, -54); ctx.lineTo(-20, -75); ctx.lineTo(4, -75); ctx.lineTo(4, -54); ctx.fill();
      ctx.beginPath(); ctx.moveTo(10, -54); ctx.lineTo(10, -75); ctx.lineTo(32, -75); ctx.lineTo(46, -54); ctx.fill();
      ctx.fillStyle = "#ffd60a"; ctx.fillRect(-75, -44, 8, 8);                                  // headlight
      ctx.fillStyle = "#e63946"; ctx.fillRect(69, -44, 6, 8);                                   // tail light
      wheel(-44, -16, 15, spin); wheel(44, -16, 15, spin); break;
    }
    case "fish": {
      const f = Math.sin(frame / 6 + o.seed) * 4;
      ctx.translate(0, -22 + f);
      ctx.fillStyle = o.color; ctx.beginPath(); ctx.ellipse(0, 0, 18, 10, 0, 0, 7); ctx.fill();
      ctx.beginPath(); ctx.moveTo(14, 0); ctx.lineTo(28, -10); ctx.lineTo(28, 10); ctx.fill();
      ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(-9, -2, 2, 0, 7); ctx.fill(); break;
    }
  }
  ctx.restore();
  if (o.x > W - 10 && o.fast >= 1.4) {                                                          // "!" warning for fast things
    ctx.save(); ctx.translate(W - 30, o.y - 30);
    ctx.fillStyle = frame % 12 < 6 ? "#ffd60a" : "#ff006e";
    ctx.beginPath(); ctx.moveTo(0, -18); ctx.lineTo(18, 14); ctx.lineTo(-18, 14); ctx.fill();
    ctx.fillStyle = "#000"; ctx.font = "900 22px Arial"; ctx.textAlign = "center"; ctx.fillText("!", 0, 11);
    ctx.restore();
  }
}

function drawKitty() {
  const k = kitty, moving = keys.left || keys.right || keys.up || keys.down;
  const flash = invincible > 0 && Math.floor(invincible / 5) % 2 === 0;
  ctx.save(); ctx.translate(k.x, k.y);
  const shadow = Math.max(0.35, 1 - k.z / 120);                     // shadow shrinks while jumping
  ctx.fillStyle = "rgba(0,0,0,.28)"; ctx.beginPath(); ctx.ellipse(0, 4, 34 * shadow, 9 * shadow, 0, 0, 7); ctx.fill();
  if (flash) { ctx.restore(); return; }
  ctx.translate(0, -k.z); ctx.scale(k.face, 1);
  const step = moving || state === "play" ? Math.sin(frame / 3) * 5 : 0;
  ctx.fillStyle = CONFIG.kittyColor;
  for (const [lx, ph] of [[-18, 1], [-6, -1], [10, 1], [22, -1]]) ctx.fillRect(lx, -18, 7, 18 + (k.z > 0 ? -6 : step * ph * 0.6)); // legs
  ctx.strokeStyle = CONFIG.kittyColor; ctx.lineWidth = 7; ctx.lineCap = "round";                                                   // tail
  ctx.beginPath(); ctx.moveTo(-26, -30); ctx.quadraticCurveTo(-48, -40, -44 + Math.sin(frame / 6) * 6, -64); ctx.stroke();
  ctx.beginPath(); ctx.ellipse(0, -32, 32, 18, 0, 0, 7); ctx.fill();                                                               // body
  ctx.fillStyle = CONFIG.stripeColor; for (const sx of [-14, -2, 10]) ctx.fillRect(sx, -48, 5, 14);
  ctx.fillStyle = CONFIG.kittyColor; ctx.beginPath(); ctx.arc(30, -52, 19, 0, 7); ctx.fill();                                      // head
  ctx.beginPath(); ctx.moveTo(16, -64); ctx.lineTo(20, -84); ctx.lineTo(30, -68); ctx.fill();                                      // ears
  ctx.beginPath(); ctx.moveTo(32, -68); ctx.lineTo(42, -84); ctx.lineTo(46, -62); ctx.fill();
  ctx.fillStyle = "#ffafcc"; ctx.beginPath(); ctx.moveTo(20, -68); ctx.lineTo(21, -79); ctx.lineTo(27, -69); ctx.fill();
  ctx.fillStyle = "#1b1b1e";
  if (k.hurt > 0) {                                                                                                                // dizzy X eyes
    ctx.strokeStyle = "#1b1b1e"; ctx.lineWidth = 2;
    for (const ex of [26, 40]) { ctx.beginPath(); ctx.moveTo(ex - 3, -58); ctx.lineTo(ex + 3, -52); ctx.moveTo(ex + 3, -58); ctx.lineTo(ex - 3, -52); ctx.stroke(); }
  } else if (k.blink > 0) { ctx.fillRect(23, -56, 7, 2); ctx.fillRect(37, -56, 7, 2); }
  else { ctx.beginPath(); ctx.ellipse(27, -55, 3, 4.5, 0, 0, 7); ctx.ellipse(40, -55, 3, 4.5, 0, 0, 7); ctx.fill(); }
  ctx.fillStyle = "#ff6b9a"; ctx.beginPath(); ctx.moveTo(45, -49); ctx.lineTo(49, -49); ctx.lineTo(47, -46); ctx.fill();        // nose
  ctx.strokeStyle = "#5a3d2e"; ctx.lineWidth = 1;                                                                                  // whiskers
  for (const wy of [-48, -45]) { ctx.beginPath(); ctx.moveTo(44, wy); ctx.lineTo(62, wy - 3 + (wy + 46.5)); ctx.stroke(); }
  if (k.hurt > 0) { ctx.beginPath(); ctx.arc(46, -42, 4, 0, Math.PI); ctx.fillStyle = "#8b0000"; ctx.fill(); }                  // open mouth (meow)
  ctx.restore();
}

function burst(x, y, color, n = 14) {
  for (let i = 0; i < n; i++) {
    const a = Math.random() * Math.PI * 2, s = 2 + Math.random() * 4;
    particles.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - 2, life: 40, color });
  }
}
function floatText(x, y, text, color) { floats.push({ x, y, text, color, life: 60 }); }

// ---------- Game loop ----------
function update() {
  frame++;
  speed = Math.min(CONFIG.maxSpeed, CONFIG.startSpeed + frame * CONFIG.speedUpRate * CONFIG.startSpeed);
  // move kitty
  const k = kitty, m = CONFIG.moveSpeed;
  if (keys.left) { k.x -= m; k.face = -1; }
  if (keys.right) { k.x += m; k.face = 1; }
  if (keys.up) k.y -= m * 0.8;
  if (keys.down) k.y += m * 0.8;
  k.x = Math.max(40, Math.min(W - 60, k.x)); k.y = Math.max(TOP + 30, Math.min(BOTTOM, k.y));
  if (keys.jump && k.z === 0) { k.vz = CONFIG.jumpPower; chirp(500); }
  k.z += k.vz; k.vz -= CONFIG.gravity; if (k.z <= 0) { k.z = 0; k.vz = 0; }
  if (Math.random() < 0.01) k.blink = 8; if (k.blink > 0) k.blink--;
  if (k.hurt > 0) k.hurt--; if (invincible > 0) invincible--;
  // spawn
  spawnTimer--;
  if (spawnTimer <= 0) { spawn(); spawnTimer = Math.max(26, CONFIG.spawnEvery - frame / 60) * (0.7 + Math.random() * 0.6); }
  // move obstacles + collisions
  for (const o of obstacles) {
    moveObstacle(o, k);
    if (!o.hit && o.bonus && Math.abs(o.x - k.x) < o.w / 2 + 22 && Math.abs(o.y - k.y) < o.d / 2 + 10) {
      o.hit = true; score += 50; burst(o.x, o.y - 20, "#ffb703"); floatText(o.x, o.y - 40, "+50 fish!", "#ffb703"); meow("happy");
    } else if (!o.hit && !o.bonus && collides(o, k)) {
      if (invincible === 0) {
        o.hit = true; lives--; invincible = 90; k.hurt = 40; crashSound(o.type);
        burst(k.x, k.y - 40, "#ff8fab", 20); floatText(k.x, k.y - 90, "MEOW!", "#fff");
        $("stage").classList.remove("shake"); void $("stage").offsetWidth; $("stage").classList.add("shake");
        if (lives <= 0) return gameOver();
      }
    }
    if (!o.passed && o.x < k.x - 40 && !o.bonus) { o.passed = true; if (!o.hit) score += 10; }
  }
  obstacles = obstacles.filter((o) => o.x > -180 && !(o.bonus && o.hit));
  if (frame % 6 === 0) score += 1;
  particles.forEach((p) => { p.x += p.vx; p.y += p.vy; p.vy += 0.2; p.life--; }); particles = particles.filter((p) => p.life > 0);
  floats.forEach((f) => { f.y -= 1.2; f.life--; }); floats = floats.filter((f) => f.life > 0);
  $("score").textContent = score; $("speed").textContent = (speed / CONFIG.startSpeed).toFixed(1);
  $("lives").textContent = lives > 10 ? "❤ x " + lives : "❤".repeat(Math.max(0, lives));
}

function render() {
  drawBackground();
  // draw everything in depth order (smaller y = further away)
  const things = obstacles.map((o) => ({ y: o.y, draw: () => drawObstacle(o) })).concat([{ y: kitty.y, draw: drawKitty }]);
  things.sort((a, b) => a.y - b.y).forEach((t) => t.draw());
  particles.forEach((p) => { ctx.globalAlpha = p.life / 40; ctx.fillStyle = p.color; ctx.beginPath(); ctx.arc(p.x, p.y, 4, 0, 7); ctx.fill(); });
  ctx.globalAlpha = 1; ctx.textAlign = "center"; ctx.font = "900 26px Segoe UI, Arial";
  floats.forEach((f) => { ctx.globalAlpha = f.life / 60; ctx.fillStyle = f.color; ctx.strokeStyle = "#5a189a"; ctx.lineWidth = 4; ctx.strokeText(f.text, f.x, f.y); ctx.fillText(f.text, f.x, f.y); });
  ctx.globalAlpha = 1;
  if (state === "pause") { ctx.fillStyle = "rgba(0,0,0,.4)"; ctx.fillRect(0, 0, W, H); ctx.fillStyle = "#fff"; ctx.font = "900 44px Segoe UI, Arial"; ctx.fillText("Paused (P)", W / 2, H / 2); }
}

function loop() {
  if (state === "play") update();
  else frame += state === "menu" ? 1 : 0;   // keep the street scrolling on the menu
  render();
  requestAnimationFrame(loop);
}

function start() {
  state = "play"; frame = 0; score = 0; lives = CONFIG.lives; speed = CONFIG.startSpeed; spawnTimer = 30;
  obstacles = []; particles = []; floats = []; invincible = 60;
  Object.assign(kitty, { x: 160, y: 340, z: 0, vz: 0, face: 1, hurt: 0 });
  document.querySelectorAll(".overlay").forEach((e) => e.remove());
  if (!muted) { audio = audio || new (window.AudioContext || window.webkitAudioContext)(); audio.resume(); }
}

function gameOver() {
  state = "over"; setTimeout(() => meow("sad"), 900);
  const o = document.createElement("div");
  o.className = "overlay";
  o.innerHTML = `<h2>Game over! Score: ${score}</h2><p>The kitty used all ${CONFIG.lives} lives.</p>
    <input id="name" maxlength="12" placeholder="Your name">
    <div><button id="save">Save Score</button> <button class="alt" id="again">Play Again</button></div><p id="msg"></p>`;
  $("stage").appendChild(o);
  $("again").onclick = start;
  $("save").onclick = async () => {
    const res = await fetch("/api/scores", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: $("name").value.trim(), score }) });
    if (res.ok) { $("msg").textContent = "Saved to the cloud!"; $("save").disabled = true; loadBoard(); }
    else $("msg").textContent = (await res.json()).error;
  };
}

// ---------- App Engine info + leaderboard ----------
async function loadInfo() {
  try {
    const d = await (await fetch("/api/info")).json();
    $("badges").innerHTML = Object.entries({ Project: d.project, Service: d.service, Version: d.version,
      Runtime: d.runtime, Instance: d.instance, "Server time": d.server_time })
      .map(([k, v], i) => `<span class="badge" style="animation-delay:${i * .1}s">${k}: <b>${v}</b></span>`).join("");
  } catch (e) { /* offline preview */ }
}
async function loadBoard() {
  try {
    const rows = await (await fetch("/api/scores")).json();
    $("board").innerHTML = rows.length
      ? rows.map((r, i) => `<li style="animation-delay:${i * .08}s">${r.name}<span>${r.score}</span></li>`).join("")
      : "<li>No scores yet</li>";
  } catch (e) { /* offline preview */ }
}

$("play").onclick = start;
$("mute").onclick = () => { muted = !muted; $("mute").textContent = "Sound: " + (muted ? "Off" : "On"); };
$("lives").textContent = "❤".repeat(CONFIG.lives);
loadInfo(); loadBoard(); setInterval(loadInfo, 10000);
loop();

// ===== MOBILE LAYOUT FIX: tap the game area to jump =====
cv.addEventListener("pointerdown", (e) => {
  if (state !== "play") return;
  keys.jump = true; setTimeout(() => { keys.jump = false; }, 120); e.preventDefault();
});
</script>
</body>
</html>
"""

if __name__ == "__main__":
    # Local testing only (Cloud Shell Web Preview uses port 8080).
    # On App Engine, Gunicorn starts the app using the entrypoint in app.yaml.
    app.run(host="0.0.0.0", port=8080, debug=True)
