#!/usr/bin/env python3
"""Render assets/render.html (beat-timed copy of user's 1.0.html) frame by frame.
Scene switches driven on exact beat frames (80.5bpm); WAAPI currentTime syncs
CSS animations to virtual time. 40 beats + tail, 30fps, 720x1280.
Audio: 3 Strikes from 0.365s, fade out at end.
"""
import subprocess, sys, os
from playwright.sync_api import sync_playwright

FPS = 30
BEAT = 60 / 80.5
SCENE_BEATS = [6, 4, 4, 4, 4, 6, 6, 6]
TOTAL = sum(SCENE_BEATS) * BEAT + 0.75
FRAMES = int(TOTAL * FPS)
OUT = os.path.expanduser('~/workspace/projects/teacher-1.0/html-render.mp4')
AUDIO = os.path.expanduser('~/workspace/user/files/3_Strikes__Explicit_-Terror_Jr.mp3')
HTML = 'file://' + os.path.expanduser('~/workspace/projects/teacher-1.0/assets/render.html')

# frame index at which each subsequent scene starts
SWITCH = []
acc = 0
for b in SCENE_BEATS[:-1]:
    acc += b
    SWITCH.append(round(acc * BEAT * FPS))

SYNC_JS = """(tms) => {
  if (!window.__vstart) window.__vstart = new WeakMap();
  for (const a of document.getAnimations()) {
    if (!window.__vstart.has(a)) window.__vstart.set(a, tms);
    try { a.pause(); a.currentTime = Math.max(0, tms - window.__vstart.get(a)); } catch(e) {}
  }
}"""

def main():
    test = '--test' in sys.argv
    ff = subprocess.Popen(
        ['ffmpeg', '-y', '-f', 'image2pipe', '-framerate', str(FPS), '-i', '-',
         '-ss', '0.365', '-t', str(TOTAL), '-i', AUDIO,
         '-filter_complex', '[1:a]afade=t=out:st=%.3f:d=1.0[a]' % (TOTAL - 1.0),
         '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
         '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-b:a', '160k',
         '-shortest', OUT],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 540, 'height': 960},
                        device_scale_factor=4/3)
        pg.goto(HTML)
        pg.evaluate("document.getElementById('play').click()")
        marks = {int(s * FPS): s for s in (1.5, 5.0, 12.0, 19.0, 24.0, 29.0)}
        for f in range(FRAMES):
            if f in SWITCH:
                pg.keyboard.press('ArrowRight')
            pg.evaluate(SYNC_JS, f * 1000 / FPS)
            shot = pg.screenshot(type='png')
            if test and f in marks:
                open(f'/tmp/frame_{marks[f]}s.png', 'wb').write(shot)
            ff.stdin.write(shot)
            if f % 150 == 0:
                print(f'frame {f}/{FRAMES}', flush=True)
        b.close()
    ff.stdin.close()
    ff.wait()
    print('done', OUT, 'switch frames', SWITCH)

if __name__ == '__main__':
    main()
