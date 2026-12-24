"""Records simulation/index.html as the short film of the README. Needs playwright with Chromium, and ffmpeg.
python simulation/film.py            film (docs/media/build.webp, build.mp4) and one picture of each stage
CHROME=path/to/chrome.exe uses another browser."""

import io, os, pathlib, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'docs/media'
FPS, RUN, REST = 12, 13.0, 3.0  # pictures a second, seconds for the plan, seconds of the finished line
W, H = 1200, 675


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
            for name, day in (('parts', 2.6), ('frame', 6.4), ('machines', 13.0), ('line', 17.6), ('run', 21.8)):
                g.evaluate('([t, s, v]) => SIM.at(t, s, v)', [day, 3.0, 0.35])
                g.screenshot(path=str(OUT / f'{name}.jpg'), type='jpeg', quality=86)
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
                '-c:v',
                'libx264',
                '-crf',
                '21',
                '-preset',
                'slow',
                '-pix_fmt',
                'yuv420p',
                '-vf',
                'scale=1200:674',
                '-movflags',
                '+faststart',
                f'{t}/build.mp4',
            ],
            check=True,
        )
        subprocess.run(
            [
                *src,
                '-vf',
                'scale=820:-1:flags=lanczos',
                '-c:v',
                'libwebp_anim',
                '-quality',
                '50',
                '-compression_level',
                '3',
                '-loop',
                '0',
                str(OUT / 'build.webp'),
            ],
            check=True,
        )
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size >> 10, 'kB')
