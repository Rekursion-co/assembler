"""Writes the 3D models that GitHub can turn in its own viewer: docs/media/*.stl, and the small ones inside README.md between marks such as <!-- stl 13 125 -->: day, number of boxes.
Needs playwright with Chromium, as film.py does. python simulation/models.py"""

import base64, os, pathlib, re

HERE = pathlib.Path(__file__).resolve().parent
ROOT, OUT = HERE.parent, HERE.parent / 'docs/media'
STAGES = (('frame', 6.4, 60), ('machines', 13.0, 90), ('finished', 99.0, 85))  # name, day, smallest piece in mm
LIMIT = 9_500_000  # bytes. GitHub shows models up to 10 MB


def ascii_stl(v):
    """Corner points in centimetres as text, the only form GitHub shows inside a page."""
    lines = ['solid assembler']
    for i in range(0, len(v), 3):
        a, q, r = v[i : i + 3]
        if len({tuple(a), tuple(q), tuple(r)}) == 3:
            lines += [
                'facet normal 0 0 0',
                'outer loop',
                *(f'vertex {x} {y} {z}' for x, y, z in (a, q, r)),
                'endloop',
                'endfacet',
            ]
    return '\n'.join([*lines, 'endsolid assembler'])


def main():
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.environ.get('CHROME') or None,
            args=['--headless=new', '--enable-gpu', '--ignore-gpu-blocklist'],
        )
        g = b.new_page()
        g.goto((HERE / 'index.html').as_uri() + '?film=1')
        g.wait_for_selector('body[data-ready]', timeout=60000)
        for name, day, least in STAGES:
            s = g.evaluate(
                '([t, l]) => { const u = new Uint8Array(SIM.stl(SIM.model(Math.min(t, SIM.END), { least: l, floor: false }))); let s = ""; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); }',
                [day, least],
            )
            raw = base64.b64decode(s)
            assert len(raw) < LIMIT, f'{name}: {len(raw)} bytes are too many for the viewer'
            (OUT / f'{name}.stl').write_bytes(raw)
            print(name, len(raw) >> 10, 'kB', (len(raw) - 84) // 50, 'triangles')
        f = ROOT / 'README.md'
        t = f.read_text(encoding='utf-8')
        for day, boxes in re.findall(r'<!-- stl ([\d.]+) (\d+) -->', t):
            v = g.evaluate(
                '([t, n]) => SIM.model(Math.min(t, SIM.END), { most: n, floor: false }).map(p => p.map(x => Math.round(x / 10)))',
                [float(day), int(boxes)],
            )
            block = f'\n\n```stl\n{ascii_stl(v)}\n```\n\n'
            t = re.sub(
                rf'(<!-- stl {re.escape(day)} {boxes} -->).*?(<!-- /stl -->)',
                lambda m: m[1] + block + m[2],
                t,
                flags=re.S,
            )
        b.close()
    f.write_text(t, encoding='utf-8', newline='\n')
    size = f.stat().st_size
    print('README', size >> 10, 'kB of 500')
    assert size < 490 * 1024, 'GitHub cuts a README at 500 KiB'


if __name__ == '__main__':
    main()
