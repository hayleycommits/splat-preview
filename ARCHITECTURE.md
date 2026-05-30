# SPLAT — Architecture

> How Splat is built. Companion to `BRAND.md` (what it is) and the prototypes (how it looks/feels).

## The product (one line)
A daily creative drop for 13–17s: one prompt for everyone, **3 minutes** to make anything, then the communal **splotch** + your **wall**. Timer kills perfectionism; no ranking, ever.

---

## Stack

```
Expo (React Native, TypeScript)        ← client, iOS + Android, file-based routing (expo-router)
   │
   ├─ Supabase JS SDK
   │
Supabase (managed)                      ← backend
   ├─ Auth            (age-gated 13+, email/OAuth)
   ├─ Postgres        (relational data + Row-Level Security)
   ├─ Storage         (creation media: png / webm / jpg)
   ├─ Realtime        (the splotch live feed + reactions)
   └─ Edge Function   (daily prompt rotation · moderation trigger · mosaic shape)
   │
Expo Push                               ← the daily-drop notification
Moderation API                          ← image + text screen before anything goes public
```

**Why this stack** (decided 2026-05-29): Expo gives app-store presence + real push (non-negotiable for a daily-drop teen app). Supabase eats the undifferentiated 80% (auth, storage, realtime, access control) so build effort goes into what *is* Splat — the timer, canvas, splotch mosaic, prompts, voice. Postgres fits the relational data far better than NoSQL; **Row-Level Security enforces privacy at the database** — a real safety asset for minors.

---

## Design system (from `ui-ux-pro-max`, on top of `BRAND.md`)
- **Style:** Vibrant & block-based (validated for youth/creative/entertainment).
- **Palette (locked, ours):** cream `#F4EFE6`, ink `#161514`, splat pink `#FF2E88`; secondary purple `#6C42E8` · blue `#16A6E0` · green `#16B866` · yellow `#FFB200` · orange `#FF6A2C`.
- **Type:** Permanent Marker (logo/display) · **Kalam** (headings, hand-drawn) · **Patrick Hand** (friendly body) · system sans + tabular figures (UI labels, the timer).
- Tokens + components live in `mobile/lib/theme.ts` and `mobile/components/`.

---

## Data model (Postgres — see `supabase/schema.sql`)

| Table | Purpose |
|---|---|
| `profiles` | 1:1 with auth user — handle, age-gate flag, free_window, push_token |
| `prompts` | one global active prompt per day (`drop_date`, `text`) |
| `creations` | user_id, drop_date, type (draw/photo/audio/text/mixed), media_url, thumb_url, seconds_taken, is_public, mod_status |
| `reactions` | creation_id, user_id, kind (cry/skull/mindblown/heart/redo) — aggregate "X felt something", never ranked |
| `friendships` | user_id, friend_id, status |

- **Wall** = `creations` filtered by user, newest first.
- **Streak** = count of distinct `drop_date` with ≥1 creation.
- **Splotch (today)** = `creations` where `drop_date = today` AND `is_public` AND `mod_status = 'approved'`.

---

## Key mechanics

**The drop**
- Edge Function (cron, daily) activates today's `prompts` row from the library — *same prompt for everyone*.
- Client schedules the user's push inside their `free_window`; the drop stays open all day (date-scoped, not minute-scoped).

**The 3-minute make**
- Client-enforced countdown; records `seconds_taken`. Auto-locks at 0:00 ("unfinished is finished").
- Make surface = the canvas editor (brush / sticker / text / colours) from the prototype. Output: a flattened PNG → Storage, plus a thumbnail.

**The splotch + mosaic**
- Realtime subscription to today's public, approved creations.
- Client renders the resolve-into-shape mosaic; **your tile is always findable**, every tile equal-sized (protects the no-comparison rule).

**Reactions** — insert a `reactions` row; surface an aggregate feeling count only. **No per-tile counts, no ranking, no "best".**

**Moderation (non-negotiable for minors)**
- Default: creations are **private / friends-only**. Going public is opt-in.
- Anything entering the public splotch passes an auto image+text screen first (`mod_status`); plus a report flow.

---

## Phased build

1. **Solo loop (MVP)** — client only: drop → make → lock → wall. Prompts from `constants/prompts.ts`, local persistence. *(~80% done in the prototypes.)*
2. **Accounts + real daily drop** — Supabase auth + DB + Storage; Edge Function prompt-of-the-day; save to wall; streaks.
3. **Social** — splotch realtime feed, reactions, friends, mosaic, moderation, push notifications.
4. **Native + scale** — app-store builds, push hardening, perf (list virtualization, image optimization).

---

## Repo layout
```
splat/
├─ BRAND.md            brand brief
├─ ARCHITECTURE.md     this file
├─ prototype.html      drop-loop prototype (reference)
├─ splat-app.html      canvas-app prototype (reference)
├─ assets/             splat character art (shared)
├─ supabase/
│   └─ schema.sql      tables + RLS policies
└─ mobile/             the Expo app
    ├─ app/            screens (expo-router): index(drop), make, splotch, wall, share
    ├─ components/     SplatButton, MarkerBadge, TimerPill, Card, CharacterTile, ReactionBar, SplotchTile
    ├─ lib/            theme.ts (design tokens), supabase.ts (client)
    ├─ constants/      prompts.ts
    └─ assets/         characters (copied from ../assets)
```
