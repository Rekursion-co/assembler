"""Records simulation/index.html as the short film of the README. Needs playwright with Chromium, and ffmpeg.
python simulation/film.py            film (docs/media/build.webp), one picture of each stage, and simulation/preview.jpg for shared links
CHROME=path/to/chrome.exe uses another browser."""

import io, os, pathlib, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'docs/media'
FPS, RUN, REST = 12, 12.5, 3.0  # pictures a second, seconds for the plan, seconds of the finished line
W, H = 1440, 810

STAGES = (  # name, day, camera: point x y z, distance, angle around, angle up
    ('parts', 2.6, [-5.2, -2.2, 0.6, 9.2, -0.80, 0.36]),
    ('frame', 6.4, [2.0, -0.6, 0.9, 9.6, -1.02, 0.34]),
    ('machines', 13.0, [3.6, -3.4, 0.75, 6.0, -1.18, 0.38]),
    ('line', 17.6, [2.2, 0.5, 0.7, 8.8, -0.86, 0.25]),
    ('run', 21.8, [3.05, 1.35, 1.25, 7.6, -1.04, 0.18]),
)
LOOK = '([t, v]) => { SIM.S.t = t; SIM.S.sec = 3; SIM.S.speed = .35; SIM.S.tour = false; Object.assign(SIM.cam, { c: v.slice(0, 3), d: v[3], a: v[4], e: v[5] }); SIM.step(0); }'
TITLE = """() => { const $ = s => document.querySelector(s); $('#count').hidden = true; $('#day').textContent = 'Assembler';
  $('#now').innerHTML = 'A workshop that builds <em>workshops.</em><small>Simulation. Nothing has been built yet.</small>'; document.head.insertAdjacentHTML('beforeend',
  `<style>.film .top{top:178px!important;width:640px}.film .day{font-size:112px}.film .now{font-size:34px;max-width:none;color:#faeed7}.now em{font-family:Newsreader;font-size:1.1em;color:#f6cfa0}.now small{display:block;margin-top:22px;font-size:18px;color:#cdd3c6}.film .top{left:56px}.film .brand{left:58px;top:54px}
  body::before{background:linear-gradient(90deg,#021213f2,#021213b0 38%,#02121300 72%)!important}</style>`); }"""


def frames(part, parts, folder):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.environ.get('CHROME') or None,
            args=[
                '--headless=new',
                '--enable-gpu',
                '--ignore-gpu-blocklist',
                '--use-angle=d3d11' if os.name == 'nt' else '--use-angle=gl',
            ],
        )
        g = b.new_page(viewport=dict(width=W, height=H))
        g.goto((HERE / 'index.html').as_uri() + '?film=1')
        g.wait_for_selector('body[data-ready]', timeout=60000)
        end = g.evaluate('SIM.END')
        n = int((RUN + REST) * FPS)
        for i in range(part, n, parts):
            s = i / FPS
            day = end * min(1.0, s / RUN) + max(0.0, s - RUN) * 0.3
            g.evaluate('([t, s, v]) => SIM.at(t, s, v)', [day, s, end / RUN])
            g.screenshot(path=str(folder / f'{i:04d}.png'))
        if part == 0:
            g.evaluate("document.body.classList.add('still')")
            for name, day, view in STAGES:
                g.evaluate(LOOK, [day, view])
                g.screenshot(path=str(OUT / f'{name}.jpg'), type='jpeg', quality=88)
            g.evaluate("document.body.classList.remove('still')")
            g.set_viewport_size(dict(width=1200, height=630))
            g.evaluate(LOOK, [21.8, [1.15, 1.35, 1.2, 8.9, -1.0, 0.17]])
            g.evaluate(TITLE)
            g.wait_for_timeout(300)
            g.screenshot(path=str(HERE / 'preview.jpg'), type='jpeg', quality=90)
        b.close()


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1:  # one of the workers
        frames(int(sys.argv[1]), int(sys.argv[2]), pathlib.Path(sys.argv[3]))
        sys.exit()
    with tempfile.TemporaryDirectory() as t:
        k = 3
        P = [subprocess.Popen([sys.executable, __file__, str(i), str(k), t]) for i in range(k)]
        if any(p.wait() for p in P):
            sys.exit('a browser stopped early')
        src = ['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', f'{t}/%04d.png']
        subprocess.run(
            [
                *src,
                '-vf',
                'scale=900:-2:flags=lanczos',
                '-c:v',
                'libwebp_anim',
                '-quality',
                '44',
                '-preset',
                'picture',
                '-compression_level',
                '2',
                '-loop',
                '0',
                str(OUT / 'build.webp'),
            ],
            check=True,
        )
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size >> 10, 'kB')
