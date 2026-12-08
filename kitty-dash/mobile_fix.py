"""Mobile layout fix for Kitty Dash.
Run inside the game folder:  python3 mobile_fix.py
It keeps a backup (main.py.bak) and only ADDS code, so your own title, colors and settings stay.
"""
import re
import shutil
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "main.py"
src = open(PATH, encoding="utf-8").read()
if "MOBILE LAYOUT FIX" in src:
    sys.exit("Fix already applied - nothing to do.")
shutil.copy(PATH, PATH + ".bak")

# 1) CSS: added at the end of <style>, so it overrides the earlier rules
CSS = """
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
"""
if "</style>" not in src:
    sys.exit("Could not find </style> - is this the Kitty Dash main.py?")
src = src.replace("</style>", CSS + "</style>", 1)
print("[ok] 1/3 mobile CSS added before </style>")

# 2) HTML: keyboard instructions only on computers, short touch instructions on phones
MOB = ('<p class="mob">Use the arrow pad below to move and <b>JUMP</b> to hop (or tap the game). '
       'Jump over small things, dodge big ones, and stay low when birds fly by. Grab fish for +50!'
       '<br><small class="rotate">Tip: turn your phone sideways for a bigger view.</small></p>')
m = re.search(r'(<div class="overlay" id="start">.*?</h2>\s*)<p>(.*?)</p>', src, re.S)
if m:
    src = src[:m.start()] + m.group(1) + '<p class="desk">' + m.group(2) + "</p>\n        " + MOB + src[m.end():]
    print("[ok] 2/3 start-screen text split into computer (.desk) and phone (.mob) versions")
else:
    print("[skip] 2/3 start-screen paragraph not found (layout fix still works)")

# 3) JS: tap the game area to jump
JS = """
// ===== MOBILE LAYOUT FIX: tap the game area to jump =====
cv.addEventListener("pointerdown", (e) => {
  if (state !== "play") return;
  keys.jump = true; setTimeout(() => { keys.jump = false; }, 120); e.preventDefault();
});
"""
i = src.rfind("</script>")
src = src[:i] + JS + src[i:]
print("[ok] 3/3 tap-to-jump added before </script>")

open(PATH, "w", encoding="utf-8").write(src)
print(f"Done. Backup saved as {PATH}.bak")
