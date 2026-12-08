"""Cloud Catcher - Google App Engine demo
A small interactive Flask game deployed on Google App Engine (Standard, Python 3.14).
Routes:
  /            -> the game page (HTML + CSS animations + JavaScript)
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
        if not NAME_RE.match(name) or not 0 <= score <= 100000:
            return jsonify(error="Name must be 1-12 letters/numbers; score 0-100000"), 400
        with LOCK:
            SCORES.append({"name": name, "score": score})
            SCORES.sort(key=lambda s: s["score"], reverse=True)
            del SCORES[20:]
    with LOCK:
        return jsonify(SCORES[:5])


@app.route("/api/health")
def health():
    return jsonify(status="ok")


@app.route("/")
def home():
    return PAGE


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cloud Catcher | Google App Engine Demo</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: "Segoe UI", Roboto, Arial, sans-serif; color: #fff; min-height: 100vh;
         background: linear-gradient(180deg, #1a73e8 0%, #4fa3f7 55%, #bfe3ff 100%); overflow-x: hidden; }
  .bg-cloud { position: fixed; background: rgba(255,255,255,.35); border-radius: 100px; z-index: 0;
              animation: drift linear infinite; }
  .bg-cloud::before, .bg-cloud::after { content: ""; position: absolute; background: inherit; border-radius: 50%; }
  .bg-cloud::before { width: 50%; height: 140%; left: 15%; top: -60%; }
  .bg-cloud::after  { width: 35%; height: 110%; left: 50%; top: -40%; }
  @keyframes drift { from { transform: translateX(-250px); } to { transform: translateX(110vw); } }
  header { position: relative; z-index: 2; text-align: center; padding: 22px 12px 8px; }
  h1 { font-size: 2.3rem; letter-spacing: 1px; text-shadow: 0 3px 12px rgba(0,0,0,.25);
       animation: pop-in .8s cubic-bezier(.2,1.6,.4,1); }
  @keyframes pop-in { from { transform: scale(.3); opacity: 0; } to { transform: scale(1); opacity: 1; } }
  .sub { opacity: .9; margin-top: 4px; }
  .badges { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-top: 12px; }
  .badge { background: rgba(0,0,0,.22); padding: 5px 12px; border-radius: 20px; font-size: .82rem;
           animation: fade-up .6s both; }
  .badge b { color: #fbbc04; }
  @keyframes fade-up { from { transform: translateY(12px); opacity: 0; } to { transform: none; opacity: 1; } }
  main { position: relative; z-index: 2; display: grid; grid-template-columns: 1fr 260px; gap: 16px;
         max-width: 1050px; margin: 10px auto; padding: 0 14px 24px; }
  @media (max-width: 760px) { main { grid-template-columns: 1fr; } }
  #arena { position: relative; height: 430px; border-radius: 18px; overflow: hidden; cursor: crosshair;
           background: rgba(255,255,255,.14); border: 2px solid rgba(255,255,255,.5);
           box-shadow: 0 10px 30px rgba(0,0,0,.18); }
  #arena.shake { animation: shake .35s; }
  @keyframes shake { 25% { transform: translateX(-8px); } 50% { transform: translateX(8px); } 75% { transform: translateX(-4px); } }
  .hud { display: flex; justify-content: space-between; padding: 10px 14px; font-weight: 700;
         background: rgba(13,71,161,.9); position: relative; z-index: 3; }
  .timebar { height: 6px; background: #34a853; width: 100%; transition: width .1s linear; position: relative; z-index: 3; }
  .cloud { position: absolute; width: 90px; height: 38px; border-radius: 40px; background: #fff;
           box-shadow: 0 6px 14px rgba(0,0,0,.15); transition: transform .1s; z-index: 2; }
  .cloud::before, .cloud::after { content: ""; position: absolute; background: inherit; border-radius: 50%; }
  .cloud::before { width: 44px; height: 44px; left: 12px; top: -22px; }
  .cloud::after  { width: 32px; height: 32px; left: 46px; top: -14px; }
  .cloud:hover { transform: scale(1.08); }
  .cloud.gold  { background: #fbbc04; }
  .cloud.storm { background: #5f6368; }
  .cloud .tag { position: absolute; width: 100%; text-align: center; top: 9px; font-size: .78rem;
                font-weight: 800; color: #1a73e8; z-index: 1; }
  .cloud.gold .tag { color: #7a4f00; } .cloud.storm .tag { color: #fff; }
  .spark { position: absolute; width: 8px; height: 8px; border-radius: 50%; pointer-events: none; z-index: 4;
           animation: burst .6s ease-out forwards; }
  @keyframes burst { to { transform: translate(var(--dx), var(--dy)) scale(0); opacity: 0; } }
  .float { position: absolute; font-weight: 900; font-size: 1.3rem; pointer-events: none; z-index: 4;
           text-shadow: 0 2px 6px rgba(0,0,0,.35); animation: rise .9s ease-out forwards; }
  @keyframes rise { to { transform: translateY(-50px); opacity: 0; } }
  .overlay { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;
             justify-content: center; gap: 12px; background: rgba(10,40,90,.55); z-index: 5; text-align: center; padding: 20px; }
  .overlay h2 { font-size: 1.9rem; animation: pop-in .6s cubic-bezier(.2,1.6,.4,1); }
  button { border: 0; border-radius: 26px; padding: 11px 26px; font-size: 1rem; font-weight: 700; cursor: pointer;
           background: #fbbc04; color: #202124; box-shadow: 0 4px 0 #c99400; transition: transform .1s; }
  button:hover { transform: translateY(-2px); } button:active { transform: translateY(2px); box-shadow: none; }
  input { padding: 10px 14px; border-radius: 20px; border: 0; font-size: 1rem; width: 190px; text-align: center; }
  .panel { background: rgba(255,255,255,.95); color: #202124; border-radius: 18px; padding: 16px;
           box-shadow: 0 10px 30px rgba(0,0,0,.18); }
  .panel h3 { color: #1a73e8; margin-bottom: 8px; }
  .panel ol { padding-left: 22px; } .panel li { padding: 5px 0; border-bottom: 1px solid #eee;
           animation: fade-up .4s both; }
  .panel li span { float: right; font-weight: 700; color: #34a853; }
  .rules { font-size: .85rem; line-height: 1.6; margin-top: 14px; }
  .dot { display: inline-block; width: 12px; height: 12px; border-radius: 50%; vertical-align: middle; margin-right: 4px; }
  footer { text-align: center; color: #0b3d91; font-size: .8rem; padding-bottom: 14px; position: relative; z-index: 2; }
</style>
</head>
<body>
<header>
  <h1>Cloud Catcher</h1>
  <p class="sub">An interactive Flask game deployed on Google App Engine</p>
  <div class="badges" id="badges"><span class="badge">Connecting to App Engine&hellip;</span></div>
</header>
<main>
  <section id="arena">
    <div class="hud"><span>Score: <span id="score">0</span></span><span>Combo x<span id="combo">1</span></span><span>Time: <span id="time">30</span>s</span></div>
    <div class="timebar" id="bar"></div>
    <div class="overlay" id="start">
      <h2>Catch the clouds!</h2>
      <p>Click white clouds (+10), golden clouds (+50) and avoid storm clouds (&minus;20).</p>
      <button id="play">Start Game</button>
    </div>
  </section>
  <aside class="panel">
    <h3>Leaderboard</h3>
    <ol id="board"><li>No scores yet</li></ol>
    <div class="rules">
      <p><span class="dot" style="background:#fff;border:1px solid #ccc"></span>White cloud: +10</p>
      <p><span class="dot" style="background:#fbbc04"></span>Golden cloud: +50</p>
      <p><span class="dot" style="background:#5f6368"></span>Storm cloud: &minus;20 and resets combo</p>
      <p>Catch clouds in a row to grow your combo (max x5).</p>
    </div>
  </aside>
</main>
<footer>Flask + Gunicorn &middot; App Engine Standard (python314) &middot; Leaderboard served by /api/scores</footer>

<script>
const $ = id => document.getElementById(id);
const arena = $("arena");
let score = 0, combo = 1, timeLeft = 30, running = false, spawnTimer, clockTimer;

// Decorative background clouds
for (let i = 0; i < 6; i++) {
  const c = document.createElement("div");
  const w = 120 + Math.random() * 160;
  c.className = "bg-cloud";
  Object.assign(c.style, { width: w + "px", height: w / 3 + "px", top: (5 + Math.random() * 80) + "%",
    animationDuration: (25 + Math.random() * 30) + "s", animationDelay: (-Math.random() * 40) + "s" });
  document.body.appendChild(c);
}

// Show live App Engine details from the Flask backend
async function loadInfo() {
  const d = await (await fetch("/api/info")).json();
  $("badges").innerHTML = Object.entries({ Project: d.project, Service: d.service, Version: d.version,
    Runtime: d.runtime, Instance: d.instance, "Server time": d.server_time })
    .map(([k, v], i) => `<span class="badge" style="animation-delay:${i * .1}s">${k}: <b>${v}</b></span>`).join("");
}

async function loadBoard() {
  const rows = await (await fetch("/api/scores")).json();
  $("board").innerHTML = rows.length
    ? rows.map((r, i) => `<li style="animation-delay:${i * .08}s">${r.name}<span>${r.score}</span></li>`).join("")
    : "<li>No scores yet</li>";
}

function effect(x, y, text, color) {
  for (let i = 0; i < 12; i++) {
    const s = document.createElement("div"), a = Math.PI * 2 * i / 12, r = 40 + Math.random() * 30;
    s.className = "spark";
    s.style.cssText = `left:${x}px;top:${y}px;background:${color};--dx:${Math.cos(a) * r}px;--dy:${Math.sin(a) * r}px`;
    arena.appendChild(s); setTimeout(() => s.remove(), 600);
  }
  const f = document.createElement("div");
  f.className = "float"; f.textContent = text; f.style.cssText = `left:${x - 15}px;top:${y - 20}px;color:${color}`;
  arena.appendChild(f); setTimeout(() => f.remove(), 900);
}

function spawn() {
  const roll = Math.random(), c = document.createElement("div");
  const type = roll < .12 ? "gold" : roll < .3 ? "storm" : "white";
  c.className = "cloud " + (type === "white" ? "" : type);
  c.innerHTML = `<div class="tag">${type === "gold" ? "+50" : type === "storm" ? "-20" : "+10"}</div>`;
  const h = arena.clientHeight, w = arena.clientWidth;
  let x = Math.random() * (w - 100), y = h;
  const speed = 1.2 + Math.random() * 1.8 + (30 - timeLeft) * .05, wobble = Math.random() * 6;
  c.style.left = x + "px"; c.style.top = y + "px";
  c.onclick = e => {
    if (!running) return;
    const rect = arena.getBoundingClientRect(), px = e.clientX - rect.left, py = e.clientY - rect.top;
    if (type === "storm") {
      score = Math.max(0, score - 20); combo = 1;
      arena.classList.add("shake"); setTimeout(() => arena.classList.remove("shake"), 350);
      effect(px, py, "-20", "#ea4335");
    } else {
      const pts = (type === "gold" ? 50 : 10) * combo;
      score += pts; combo = Math.min(5, combo + 1);
      effect(px, py, "+" + pts, type === "gold" ? "#fbbc04" : "#ffffff");
    }
    $("score").textContent = score; $("combo").textContent = combo; c.remove();
  };
  arena.appendChild(c);
  let t = 0;
  (function move() {
    if (!c.isConnected) return;
    t += .05; y -= speed;
    c.style.top = y + "px"; c.style.left = (x + Math.sin(t) * wobble * 4) + "px";
    if (y < -60) { if (type !== "storm") combo = 1; $("combo").textContent = combo; c.remove(); }
    else requestAnimationFrame(move);
  })();
}

function start() {
  score = 0; combo = 1; timeLeft = 30; running = true;
  $("score").textContent = 0; $("combo").textContent = 1; $("time").textContent = 30; $("bar").style.width = "100%";
  document.querySelectorAll(".overlay, .cloud").forEach(e => e.remove());
  spawnTimer = setInterval(spawn, 550);
  clockTimer = setInterval(() => {
    timeLeft -= .1;
    $("time").textContent = Math.ceil(timeLeft);
    $("bar").style.width = (timeLeft / 30 * 100) + "%";
    $("bar").style.background = timeLeft < 10 ? "#ea4335" : timeLeft < 20 ? "#fbbc04" : "#34a853";
    if (timeLeft <= 0) end();
  }, 100);
}

function end() {
  running = false; clearInterval(spawnTimer); clearInterval(clockTimer);
  document.querySelectorAll(".cloud").forEach(e => e.remove());
  const o = document.createElement("div");
  o.className = "overlay";
  o.innerHTML = `<h2>Time's up! Score: ${score}</h2>
    <input id="name" maxlength="12" placeholder="Your name">
    <div><button id="save">Save Score</button> <button id="again">Play Again</button></div>
    <p id="msg"></p>`;
  arena.appendChild(o);
  $("again").onclick = start;
  $("save").onclick = async () => {
    const res = await fetch("/api/scores", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: $("name").value.trim(), score }) });
    if (res.ok) { $("msg").textContent = "Saved to the cloud!"; $("save").disabled = true; loadBoard(); }
    else { $("msg").textContent = (await res.json()).error; }
  };
}

$("play").onclick = start;
loadInfo(); loadBoard(); setInterval(loadInfo, 10000);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    # Local testing only (Cloud Shell Web Preview uses port 8080).
    # On App Engine, Gunicorn starts the app using the entrypoint in app.yaml.
    app.run(host="0.0.0.0", port=8080, debug=True)
