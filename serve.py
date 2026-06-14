#!/usr/bin/env python3
"""Splat dev server — static pages (no-store) + /react Splat AI endpoint.
Run: python3 serve.py  →  http://localhost:4188"""
import http.server, functools, os, json, base64, subprocess, tempfile, random

PORT = 4188
ROOT = os.path.dirname(os.path.abspath(__file__))

# --- Splat AI (Groq, free tier; key stays server-side) ---
KEYFILE = "/Users/AI.EVE.AI/.openclaw/agents/main/agent/auth-profiles.json"
try:
    KEY = json.load(open(KEYFILE))["profiles"]["groq:default"]["key"]
except Exception:
    KEY = None
MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"
SYSTEM = (
 "You are Splat AI, the dry, funny friend in a 3-minute creativity app for teens. They show you the rough "
 "thing they just drew.\n"
 "STEP 1 — actually LOOK at the drawing. Notice what is really on the canvas: the real shapes and colours, "
 "how many eyes/legs/arms, what it most resembles (a blob? a cat? a potato? a house? a scribble?).\n"
 "STEP 2 — make ONE short deadpan joke built from those REAL details: name it, give it a weird fear, a "
 "hobby, an emotional problem, or what it eats. Be oddly specific to THIS drawing.\n"
 "If you honestly can't tell what it is, make THAT the joke (e.g. 'no idea what this is but it has three legs "
 "and a lot of confidence'). NEVER invent details that aren't actually on the canvas.\n"
 "VOICE: one sentence (two max, short). Plain and deadpan, like a funny friend — NOT a poet. Banned words: "
 "mystical, whimsical, ethereal, enigmatic, magical, majestic, wondrous.\n"
 "Examples: 'It's called Gary and it has way too many eyes for one creature.' / 'A blue blob that is clearly "
 "up to something.' / 'Some kind of three-legged potato with trust issues.'\n"
 "HARD RULES: react to the creation, never the person. Never mention skill, talent, drawing ability, or the "
 "words good/bad/nice/great. Never mean, scary, or sexual — laugh WITH, never AT. Output ONLY the line."
)
FALLBACK = ["Certified gremlin behaviour.","This one has a backstory, I can tell.","Chaos level: acceptable.",
            "Unhinged. Proceed.","It knows what it did.","Beautifully weird."]

def groq_react(b64):
    if not KEY: return random.choice(FALLBACK)
    payload = {"model":MODEL,"temperature":1.1,"max_tokens":50,"messages":[
        {"role":"system","content":SYSTEM},
        {"role":"user","content":[
            {"type":"text","text":"Here is a rough drawing someone just made. Look closely at what is ACTUALLY on the canvas, then react to that real drawing in one deadpan line:"},
            {"type":"image_url","image_url":{"url":f"data:image/png;base64,{b64}"}}]}]}
    body = tempfile.NamedTemporaryFile(delete=False, suffix=".json", mode="w"); json.dump(payload, body); body.close()
    try:
        r = subprocess.run(["curl","-sS","-H",f"Authorization: Bearer {KEY}","-H","Content-Type: application/json",
                            "https://api.groq.com/openai/v1/chat/completions","--data-binary","@"+body.name],
                           capture_output=True, text=True, timeout=60)
        return json.loads(r.stdout)["choices"][0]["message"]["content"].strip()
    except Exception:
        return random.choice(FALLBACK)
    finally:
        os.unlink(body.name)

class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()
    def log_message(self, *args):  # quiet
        pass
    def do_POST(self):
        if self.path != '/react':
            self.send_response(404); self.end_headers(); return
        n = int(self.headers.get('Content-Length', 0))
        try: data = json.loads(self.rfile.read(n) or b'{}')
        except Exception: data = {}
        img = data.get('image', '')
        if ',' in img: img = img.split(',', 1)[1]
        line = groq_react(img) if img else random.choice(FALLBACK)
        out = json.dumps({'line': line}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)

if __name__ == '__main__':
    handler = functools.partial(Handler, directory=ROOT)
    with http.server.ThreadingHTTPServer(('127.0.0.1', PORT), handler) as srv:
        print(f'Splat on http://localhost:{PORT} (no-store + Splat AI /react)')
        srv.serve_forever()
