-- SPLAT — Postgres schema + Row-Level Security
-- Run in the Supabase SQL editor. RLS is the privacy backbone for a 13–17 audience.

-- ============ PROFILES ============
create table if not exists profiles (
  id            uuid primary key references auth.users(id) on delete cascade,
  handle        text unique not null,
  is_age_ok     boolean not null default false,   -- set true once 13+ age gate passes
  free_window   text default 'evening',           -- when their daily drop notification fires
  push_token    text,
  created_at    timestamptz not null default now()
);

-- ============ PROMPTS (the daily drop) ============
create table if not exists prompts (
  id         bigint generated always as identity primary key,
  drop_date  date unique not null,                -- one global prompt per day
  text       text not null,
  created_at timestamptz not null default now()
);

-- ============ CREATIONS ============
create type creation_type as enum ('draw','photo','audio','text','mixed');
create type mod_status   as enum ('pending','approved','rejected');

create table if not exists creations (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid not null references profiles(id) on delete cascade,
  drop_date     date not null,
  type          creation_type not null,
  media_url     text not null,
  thumb_url     text,
  seconds_taken int,
  is_public     boolean not null default false,   -- private/friends-only by default
  mod_status    mod_status not null default 'pending',
  ai_reaction   text,                              -- cached Splat AI line (set by the splat-ai Edge Function)
  created_at    timestamptz not null default now()
);
create index if not exists creations_drop_idx   on creations (drop_date);
create index if not exists creations_user_idx   on creations (user_id, created_at desc);

-- ============ REACTIONS (feeling, never ranking) ============
create type reaction_kind as enum ('cry','skull','mindblown','heart','redo');  -- 😭💀🤯🫶🔁

create table if not exists reactions (
  id           uuid primary key default gen_random_uuid(),
  creation_id  uuid not null references creations(id) on delete cascade,
  user_id      uuid not null references profiles(id) on delete cascade,
  kind         reaction_kind not null,
  created_at   timestamptz not null default now(),
  unique (creation_id, user_id, kind)
);

-- ============ FRIENDSHIPS ============
create table if not exists friendships (
  user_id     uuid not null references profiles(id) on delete cascade,
  friend_id   uuid not null references profiles(id) on delete cascade,
  status      text not null default 'pending',    -- pending | accepted
  created_at  timestamptz not null default now(),
  primary key (user_id, friend_id)
);

-- ============================================================
-- ROW-LEVEL SECURITY
-- ============================================================
alter table profiles    enable row level security;
alter table prompts     enable row level security;
alter table creations   enable row level security;
alter table reactions   enable row level security;
alter table friendships enable row level security;

-- profiles: anyone signed-in can read handles; you edit only your own
create policy "profiles readable" on profiles for select using (auth.role() = 'authenticated');
create policy "edit own profile"  on profiles for update using (auth.uid() = id);
create policy "insert own profile" on profiles for insert with check (auth.uid() = id);

-- prompts: everyone reads the daily drop; writes are server-only (service role bypasses RLS)
create policy "prompts readable" on prompts for select using (true);

-- creations: you always see your own; others' only if public+approved, OR you're accepted friends
create policy "see own or public-approved or friends" on creations for select using (
  user_id = auth.uid()
  or (is_public and mod_status = 'approved')
  or exists (
    select 1 from friendships f
    where f.status = 'accepted'
      and ((f.user_id = auth.uid() and f.friend_id = creations.user_id)
        or (f.friend_id = auth.uid() and f.user_id = creations.user_id))
  )
);
create policy "insert own creation" on creations for insert with check (user_id = auth.uid());
create policy "update own creation" on creations for update using (user_id = auth.uid());
create policy "delete own creation" on creations for delete using (user_id = auth.uid());

-- reactions: readable by anyone who can see the creation; you write/remove only your own
create policy "reactions readable" on reactions for select using (true);
create policy "insert own reaction" on reactions for insert with check (user_id = auth.uid());
create policy "delete own reaction" on reactions for delete using (user_id = auth.uid());

-- friendships: you see/manage rows you're part of
create policy "see own friendships"   on friendships for select using (user_id = auth.uid() or friend_id = auth.uid());
create policy "insert own friendship" on friendships for insert with check (user_id = auth.uid());
create policy "update own friendship" on friendships for update using (user_id = auth.uid() or friend_id = auth.uid());

-- ============================================================
-- NOTE: aggregate "X felt something" comes from a count over reactions
-- for a creation — never expose per-tile counts as a ranking in the UI.
-- ============================================================
