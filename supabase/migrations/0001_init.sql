-- Story AI: initial schema
--
-- ACCESS MODEL
-- The FastAPI backend authenticates users via Telegram initData and talks to
-- Postgres with the service-role key (which bypasses RLS). RLS is still enabled
-- on every table as defence in depth: with RLS on and no policy, the anon and
-- authenticated roles can read/write nothing. The owner policies below key on
-- auth.uid() = users.id, so isolation holds automatically if the backend later
-- mints Supabase JWTs whose `sub` is users.id.
-- Never expose the service-role key to the frontend.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------- helpers
create or replace function public.set_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end $$;

-- ------------------------------------------------------------------ users
create table public.users (
  id            uuid primary key default gen_random_uuid(),
  telegram_id   bigint not null unique,
  username      text,
  first_name    text,
  last_name     text,
  language_code text not null default 'uz' check (language_code in ('uz','ru','en')),
  is_banned     boolean not null default false,
  last_seen_at  timestamptz,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);

create table public.profiles (
  user_id              uuid primary key references public.users(id) on delete cascade,
  display_name         text,
  avatar_url           text,
  timezone             text,
  onboarding_completed boolean not null default false,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now()
);

-- ---------------------------------------------------------- subscriptions
create table public.subscriptions (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.users(id) on delete cascade,
  plan       text not null check (plan in ('free','pro','business')),
  status     text not null default 'active' check (status in ('active','expired','cancelled')),
  starts_at  timestamptz not null default now(),
  expires_at timestamptz,  -- null only for the free plan
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (plan = 'free' or expires_at is not null),
  check (expires_at is null or expires_at > starts_at)
);
create index subscriptions_user_idx on public.subscriptions (user_id, status, expires_at desc);
-- at most one active subscription per user
create unique index subscriptions_one_active_idx on public.subscriptions (user_id) where status = 'active';

-- --------------------------------------------------------------- payments
create table public.payments (
  id                  uuid primary key default gen_random_uuid(),
  user_id             uuid not null references public.users(id) on delete restrict,
  subscription_id     uuid references public.subscriptions(id) on delete set null,
  provider            text not null,
  provider_payment_id text not null,
  plan                text check (plan in ('pro','business')),
  amount_minor        bigint not null check (amount_minor > 0),  -- smallest currency unit
  currency            text not null default 'UZS',
  status              text not null default 'pending' check (status in ('pending','verified','failed','refunded')),
  verified_at         timestamptz,
  created_at          timestamptz not null default now(),
  updated_at          timestamptz not null default now(),
  -- the same provider payment can never be processed twice
  unique (provider, provider_payment_id),
  check (status <> 'verified' or verified_at is not null)
);
create index payments_user_idx on public.payments (user_id, created_at desc);

-- ------------------------------------------------------- generation_jobs
create table public.generation_jobs (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null references public.users(id) on delete cascade,
  kind            text not null check (kind in ('ideas','text','image','video','reel','video_search')),
  status          text not null default 'queued' check (status in ('queued','running','succeeded','failed','cancelled')),
  provider        text,
  provider_job_id text,
  input           jsonb not null default '{}'::jsonb,
  output          jsonb,
  error_code      text,
  error_message   text,
  attempts        integer not null default 0 check (attempts >= 0),
  cost_micro_usd  bigint not null default 0 check (cost_micro_usd >= 0),  -- provider cost in 1e-6 USD
  credits_charged integer not null default 0 check (credits_charged >= 0),
  started_at      timestamptz,
  finished_at     timestamptz,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  -- a job is only "succeeded" once finished
  check (status <> 'succeeded' or finished_at is not null)
);
create index generation_jobs_user_idx   on public.generation_jobs (user_id, created_at desc);
create index generation_jobs_status_idx on public.generation_jobs (status, created_at) where status in ('queued','running');
create index generation_jobs_failed_idx on public.generation_jobs (created_at desc) where status = 'failed';

-- -------------------------------------------------- generated content
create table public.generated_texts (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.users(id) on delete cascade,
  job_id     uuid references public.generation_jobs(id) on delete set null,
  kind       text not null,                -- caption, story_text, headline, hashtags, ...
  style      text,
  language   text check (language in ('uz','ru','en')),
  title      text,
  body       text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index generated_texts_user_idx on public.generated_texts (user_id, created_at desc);

create table public.generated_images (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.users(id) on delete cascade,
  job_id       uuid references public.generation_jobs(id) on delete set null,
  prompt       text not null,
  style        text,
  aspect_ratio text not null check (aspect_ratio in ('9:16','1:1','4:5')),
  storage_path text not null,              -- private bucket path, served via signed URL
  title        text,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create index generated_images_user_idx on public.generated_images (user_id, created_at desc);

create table public.generated_videos (
  id               uuid primary key default gen_random_uuid(),
  user_id          uuid not null references public.users(id) on delete cascade,
  job_id           uuid references public.generation_jobs(id) on delete set null,
  prompt           text,
  script           text,
  storage_path     text not null,
  duration_seconds numeric(6,2) check (duration_seconds is null or duration_seconds > 0),
  title            text,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index generated_videos_user_idx on public.generated_videos (user_id, created_at desc);

create table public.video_search_history (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.users(id) on delete cascade,
  query        text not null,
  provider     text not null,
  result_count integer not null default 0 check (result_count >= 0),
  created_at   timestamptz not null default now()
);
create index video_search_history_user_idx on public.video_search_history (user_id, created_at desc);

-- ---------------------------------------------------------- saved_content
create table public.saved_content (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.users(id) on delete cascade,
  content_type text not null check (content_type in ('text','image','video','video_link','draft')),
  ref_id       uuid,                        -- id in the matching generated_* table
  title        text,
  url          text,                        -- for saved external video links (original source URL)
  source       text,                        -- attribution for external links
  is_favorite  boolean not null default false,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  check (content_type <> 'video_link' or (url is not null and source is not null))
);
create index saved_content_user_idx on public.saved_content (user_id, created_at desc);
create index saved_content_fav_idx  on public.saved_content (user_id) where is_favorite;

-- -------------------------------------------------------------- templates
create table public.templates (
  id         uuid primary key default gen_random_uuid(),
  kind       text not null check (kind in ('text','image','ideas','video')),
  title      jsonb not null,                -- {"uz": "...", "ru": "...", "en": "..."}
  prompt     text not null,
  min_plan   text not null default 'free' check (min_plan in ('free','pro','business')),
  is_active  boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ----------------------------------------------- limits and usage ledger
create table public.usage_limits (
  id           uuid primary key default gen_random_uuid(),
  plan         text not null check (plan in ('free','pro','business')),
  feature      text not null check (feature in ('ideas','text','image','video_search','reel','saved_items','history_days')),
  period       text not null default 'day' check (period in ('day','month','total')),
  limit_value  integer not null check (limit_value >= 0),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  unique (plan, feature)
);

-- Append-only ledger. Positive delta = credits/quota granted, negative = consumed.
create table public.usage_transactions (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.users(id) on delete cascade,
  feature    text not null,                 -- includes 'video_credits'
  delta      integer not null check (delta <> 0),
  reason     text not null check (reason in ('generation','refund','purchase','grant','adjustment')),
  job_id     uuid references public.generation_jobs(id) on delete set null,
  payment_id uuid references public.payments(id) on delete set null,
  created_at timestamptz not null default now()
);
create index usage_transactions_user_idx on public.usage_transactions (user_id, feature, created_at desc);
-- a job can be charged once and refunded once
create unique index usage_transactions_job_once_idx on public.usage_transactions (job_id, feature, reason) where job_id is not null;

-- ---------------------------------------------------------- notifications
create table public.notifications (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.users(id) on delete cascade,
  kind       text not null,
  payload    jsonb not null default '{}'::jsonb,
  sent_at    timestamptz,
  read_at    timestamptz,
  created_at timestamptz not null default now()
);
create index notifications_user_idx   on public.notifications (user_id, created_at desc);
create index notifications_unsent_idx on public.notifications (created_at) where sent_at is null;

-- -------------------------------------------------------------- admin_logs
create table public.admin_logs (
  id               uuid primary key default gen_random_uuid(),
  admin_telegram_id bigint not null,
  action           text not null,
  target_type      text,
  target_id        text,
  details          jsonb not null default '{}'::jsonb,
  created_at       timestamptz not null default now()
);
create index admin_logs_created_idx on public.admin_logs (created_at desc);

-- -------------------------------------------------- updated_at triggers
do $$
declare t text;
begin
  foreach t in array array[
    'users','profiles','subscriptions','payments','generation_jobs','generated_texts',
    'generated_images','generated_videos','saved_content','templates','usage_limits'
  ] loop
    execute format(
      'create trigger %I before update on public.%I for each row execute function public.set_updated_at()',
      t || '_set_updated_at', t);
  end loop;
end $$;

-- ===================================================================== RLS
do $$
declare t text;
begin
  foreach t in array array[
    'users','profiles','subscriptions','payments','generation_jobs','generated_texts',
    'generated_images','generated_videos','video_search_history','saved_content','templates',
    'usage_limits','usage_transactions','notifications','admin_logs'
  ] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('alter table public.%I force row level security', t);
  end loop;
end $$;

-- users: read own row; may only change harmless columns (see column grants below)
create policy users_select_own on public.users for select to authenticated using (id = auth.uid());
create policy users_update_own on public.users for update to authenticated using (id = auth.uid()) with check (id = auth.uid());
revoke update on public.users from authenticated;
grant update (language_code, username, first_name, last_name) on public.users to authenticated;

-- profiles: full control of own row
create policy profiles_select_own on public.profiles for select to authenticated using (user_id = auth.uid());
create policy profiles_insert_own on public.profiles for insert to authenticated with check (user_id = auth.uid());
create policy profiles_update_own on public.profiles for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

-- billing and quota data: read-only for the owner; only the backend writes
create policy subscriptions_select_own      on public.subscriptions      for select to authenticated using (user_id = auth.uid());
create policy payments_select_own           on public.payments           for select to authenticated using (user_id = auth.uid());
create policy usage_transactions_select_own on public.usage_transactions for select to authenticated using (user_id = auth.uid());
create policy generation_jobs_select_own    on public.generation_jobs    for select to authenticated using (user_id = auth.uid());

-- generated content: owner can read and delete; creation goes through the backend
create policy generated_texts_select_own  on public.generated_texts  for select to authenticated using (user_id = auth.uid());
create policy generated_texts_delete_own  on public.generated_texts  for delete to authenticated using (user_id = auth.uid());
create policy generated_images_select_own on public.generated_images for select to authenticated using (user_id = auth.uid());
create policy generated_images_delete_own on public.generated_images for delete to authenticated using (user_id = auth.uid());
create policy generated_videos_select_own on public.generated_videos for select to authenticated using (user_id = auth.uid());
create policy generated_videos_delete_own on public.generated_videos for delete to authenticated using (user_id = auth.uid());

create policy video_search_history_select_own on public.video_search_history for select to authenticated using (user_id = auth.uid());
create policy video_search_history_delete_own on public.video_search_history for delete to authenticated using (user_id = auth.uid());

-- saved content: full control of own rows
create policy saved_content_select_own on public.saved_content for select to authenticated using (user_id = auth.uid());
create policy saved_content_insert_own on public.saved_content for insert to authenticated with check (user_id = auth.uid());
create policy saved_content_update_own on public.saved_content for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy saved_content_delete_own on public.saved_content for delete to authenticated using (user_id = auth.uid());

-- notifications: owner reads and marks as read
create policy notifications_select_own on public.notifications for select to authenticated using (user_id = auth.uid());
create policy notifications_update_own on public.notifications for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
revoke update on public.notifications from authenticated;
grant update (read_at) on public.notifications to authenticated;

-- shared reference data: readable by any signed-in user, writable only by the backend
create policy templates_select_active on public.templates    for select to authenticated using (is_active);
create policy usage_limits_select_all on public.usage_limits for select to authenticated using (true);

-- admin_logs: no policy on purpose -> unreachable except via the service role.

-- ------------------------------------------------------------ seed data
-- Starting limits. These are configurable placeholders, not market-tested numbers.
insert into public.usage_limits (plan, feature, period, limit_value) values
  ('free','ideas','day',5),   ('free','text','day',10),  ('free','image','day',3),
  ('free','video_search','day',10), ('free','reel','day',0), ('free','saved_items','total',50), ('free','history_days','total',7),
  ('pro','ideas','day',30),   ('pro','text','day',80),   ('pro','image','day',20),
  ('pro','video_search','day',60), ('pro','reel','day',10), ('pro','saved_items','total',500), ('pro','history_days','total',90),
  ('business','ideas','day',100), ('business','text','day',300), ('business','image','day',80),
  ('business','video_search','day',200), ('business','reel','day',40), ('business','saved_items','total',5000), ('business','history_days','total',365);
