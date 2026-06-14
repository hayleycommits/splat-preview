// Splat AI Edge Function — reacts to a kid's drawing in the dry, deadpan Splat voice.
// Ported from the web prototype (site/splat-ai-server.py). The Groq key NEVER reaches
// the client; it lives here as the GROQ_API_KEY function secret.
//
// Contract (called from mobile/services/splatAI.ts):
//   POST  { creationId: string, imageUrl: string }   // imageUrl = public URL or data: URL
//   ->    { line: string }
//
// Caching: if creationId is a real creations row, the line is written to
// creations.ai_reaction (service role) so repeat views never re-hit Groq.
//
// Deploy:  supabase functions deploy splat-ai
// Secret:  supabase secrets set GROQ_API_KEY=gsk_...
//
// deno-lint-ignore-file no-explicit-any
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2';

const GROQ_API_KEY = Deno.env.get('GROQ_API_KEY') ?? '';
const MODEL = 'meta-llama/llama-4-scout-17b-16e-instruct';

// Single source of truth for the voice — kept identical to mobile/services/splatAI.ts SPLAT_AI_SYSTEM.
const SYSTEM = `You are Splat AI, the dry, funny friend in a 3-minute creativity app for teens. They show you the rough thing they just drew.
STEP 1 — actually LOOK at the drawing. Notice what is really on the canvas: the real shapes and colours, how many eyes/legs/arms, what it most resembles (a blob? a cat? a potato? a house? a scribble?).
STEP 2 — make ONE short deadpan joke built from those REAL details: name it, give it a weird fear, a hobby, an emotional problem, or what it eats. Be oddly specific to THIS drawing.
If you honestly can't tell what it is, make THAT the joke ("no idea what this is but it has three legs and a lot of confidence"). NEVER invent details that aren't on the canvas.
VOICE: one sentence (two max, short). Plain and deadpan, NOT a poet. Banned words: mystical, whimsical, ethereal, enigmatic, magical, majestic, wondrous.
Examples: "It's called Gary and it has way too many eyes for one creature." / "A blue blob that is clearly up to something." / "Some kind of three-legged potato with trust issues."
HARD RULES: react to the creation, never the person. Never mention skill, talent, drawing, or the words good/bad/nice/great. Never mean, scary, or sexual — laugh WITH, never AT. Output ONLY the line.`;

const FALLBACK = [
  'Certified gremlin behaviour.',
  'This one has a backstory, I can tell.',
  'Chaos level: acceptable.',
  'Unhinged. Proceed.',
  'It knows what it did.',
  'Beautifully weird.',
];
const fallback = () => FALLBACK[Math.floor(Math.random() * FALLBACK.length)];

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
};
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, 'Content-Type': 'application/json' } });

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

async function groqReact(imageUrl: string): Promise<string> {
  if (!GROQ_API_KEY) return fallback();
  const payload = {
    model: MODEL,
    temperature: 1.1,
    max_tokens: 50,
    messages: [
      { role: 'system', content: SYSTEM },
      {
        role: 'user',
        content: [
          {
            type: 'text',
            text: 'Here is a rough drawing someone just made. Look closely at what is ACTUALLY on the canvas, then react to that real drawing in one deadpan line:',
          },
          { type: 'image_url', image_url: { url: imageUrl } },
        ],
      },
    ],
  };
  try {
    const r = await fetch('https://api.groq.com/openai/v1/chat/completions', {
      method: 'POST',
      headers: { Authorization: `Bearer ${GROQ_API_KEY}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!r.ok) return fallback(); // 429 / 5xx -> never break for the kid
    const data: any = await r.json();
    const line = data?.choices?.[0]?.message?.content?.trim();
    return line || fallback();
  } catch {
    return fallback();
  }
}

Deno.serve(async (req: Request) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  if (req.method !== 'POST') return json({ line: fallback() }, 405);

  let creationId = '';
  let imageUrl = '';
  try {
    const body = await req.json();
    creationId = String(body?.creationId ?? '');
    imageUrl = String(body?.imageUrl ?? '');
  } catch {
    return json({ line: fallback() }, 400);
  }
  if (!imageUrl) return json({ line: fallback() });

  const line = await groqReact(imageUrl);

  // Best-effort cache to creations.ai_reaction (only for real DB rows).
  if (UUID_RE.test(creationId)) {
    try {
      const supabase = createClient(
        Deno.env.get('SUPABASE_URL') ?? '',
        Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
      );
      await supabase.from('creations').update({ ai_reaction: line }).eq('id', creationId);
    } catch {
      // caching is non-critical — ignore
    }
  }

  return json({ line });
});
