"""Runs on each vision computer: gives one fresh picture of a camera on request. python camera.py cameras.csv 8090
cameras.csv: name,device,exposure. python camera.py --find shows which device sees what, one picture for each, to fill in the table. Never yet run with a real camera.
All cameras of a computer hang on a few USB hubs with 480 Mbit/s each. One open camera asks for a good part of that, also while nobody wants a picture. So only one camera is open at a time, and it sends compressed pictures (MJPG).
The last one stays open until another is asked for: four pictures in a row need no new start.
Asked for stripe 0 to 3, it first sends the number to the stripe lamp (GET on the address in STRIPE) and waits for it to settle.
"""

import csv, sys, threading, time, urllib.parse, urllib.request, http.server, os, glob

STRIPE = os.environ.get('STRIPE_LAMP', '')
SIZE = {'usb': (2592, 1944), 'csi': (4608, 2592)}  # IMX335 on USB, IMX708 on the ribbon cable: as large as the chip
START = 0.4  # s: exposure and gain have settled after the start


class Hub:
    """The one place through which cameras are opened. Whoever wants another camera waits until the picture before is ready."""

    def __init__(s):
        s.lock, s.now = threading.Lock(), None

    def take(s, cam):
        with s.lock:
            if s.now is not cam:
                s.close()
            for go in range(2):
                try:
                    if s.now is None:
                        cam.c, s.now = cam.open(), cam
                        time.sleep(START)
                    return cam.read()
                except OSError:
                    s.close()
                    if go:
                        raise

    def close(s):
        if s.now is not None:
            try:
                s.now.c.release()
            finally:
                s.now.c, s.now = None, None


class Cam:
    def __init__(s, dev, exposure, open_=None, hub=None, size=None):
        s.dev, s.exp, s.c = dev, exposure, None
        s.kind = 'csi' if dev.startswith('csi') else 'usb'
        s.open = open_ or s._open
        s.hub = hub or HUB
        s.size = size or SIZE[s.kind]

    def _open(s):
        import cv2

        d = s.dev.removeprefix('csi')
        c = cv2.VideoCapture(int(d) if d.isdigit() else d, cv2.CAP_V4L2 if sys.platform == 'linux' else cv2.CAP_ANY)
        if not c.isOpened():
            c.release()
            raise OSError(f'camera {s.dev} is not there')
        if (
            s.kind == 'usb'
        ):  # before the size: the driver offers the full size at a useful speed only when it is compressed
            c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
        c.set(cv2.CAP_PROP_FRAME_WIDTH, s.size[0])
        c.set(cv2.CAP_PROP_FRAME_HEIGHT, s.size[1])
        c.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        c.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
        c.set(cv2.CAP_PROP_EXPOSURE, float(s.exp or 100))
        return c

    def read(s):
        """The driver keeps old pictures: throw three away, so the part is really the one that stands there now."""
        for _ in range(3):
            s.c.grab()
        ok, im = s.c.read()
        if not ok:
            raise OSError(f'camera {s.dev} gives no picture')
        if (im.shape[1], im.shape[0]) != tuple(s.size):
            raise OSError(f'camera {s.dev} gives {im.shape[1]} x {im.shape[0]}, wanted {s.size[0]} x {s.size[1]}')
        return im

    def shot(s):
        return s.hub.take(s)


HUB = Hub()


def grey(im):
    """For holes.py: grey, and half as many pixels each way."""
    import cv2, holes

    return cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), holes.SIZE, interpolation=cv2.INTER_AREA)


def server(cams, port, lamp=None):
    import cv2

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s):
            u = urllib.parse.urlparse(s.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            c = cams.get(q.get('name'))
            if u.path != '/shot' or c is None:
                s.send_error(404)
                return
            try:
                if q.get('stripe', '0') != '0' or lamp:
                    (lamp or (lambda i: STRIPE and urllib.request.urlopen(STRIPE + i, timeout=2).read()))(
                        q.get('stripe', '0')
                    )
                    time.sleep(0.05)
                b = cv2.imencode('.png', c.shot(), [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes()
            except Exception as e:
                s.send_error(503, str(e)[:80])
                return
            s.send_response(200)
            s.send_header('Content-Type', 'image/png')
            s.send_header('Content-Length', str(len(b)))
            s.end_headers()
            s.wfile.write(b)

        def log_message(s, *a):
            pass

    return http.server.ThreadingHTTPServer(('', port), H)


if __name__ == '__main__':
    if '--find' in sys.argv:
        import cv2

        # the name by the socket of the hub stays the same after every start, the number does not
        for i, d in enumerate(sorted(glob.glob('/dev/v4l/by-path/*-index0')) or map(str, range(24))):
            try:
                im = Cam(d, '').shot()
            except OSError as e:
                if '/' in d:
                    print(d, e)
                continue
            cv2.imwrite(f'camera_{i}.png', im)
            print(d, im.shape, f'camera_{i}.png')
        sys.exit()
    server(
        {r['name']: Cam(r['device'], r['exposure']) for r in csv.DictReader(open(sys.argv[1], encoding='utf-8'))},
        int(sys.argv[2]),
    ).serve_forever()
