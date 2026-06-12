#!/usr/bin/env python3
"""Splat dev server — http.server with real no-store headers so Chrome
never serves stale HTML/art/stickers (meta tags alone don't cut it)."""
import http.server, functools, os

PORT = 4188
ROOT = os.path.dirname(os.path.abspath(__file__))

class NoStoreHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()
    def log_message(self, *args):  # quiet
        pass

if __name__ == '__main__':
    handler = functools.partial(NoStoreHandler, directory=ROOT)
    with http.server.ThreadingHTTPServer(('127.0.0.1', PORT), handler) as srv:
        print(f'Splat on http://localhost:{PORT} (no-store)')
        srv.serve_forever()
