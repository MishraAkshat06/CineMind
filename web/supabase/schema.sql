-- CineMind Supabase Postgres Schema + Row Level Security (RLS)
-- Review in the Supabase SQL Editor before executing.

-- Profile row is created automatically on signup
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  avatar_url text,
  favorite_genres text[] not null default '{}',
  onboarded boolean not null default false,
  created_at timestamptz not null default now()
);

create table if not exists public.user_ratings (
  user_id uuid not null references auth.users(id) on delete cascade,
  movie_id int not null,
  rating numeric(2,1) not null check (rating between 0.5 and 5),
  created_at timestamptz not null default now(),
  primary key (user_id, movie_id)
);

create table if not exists public.feedback (
  user_id uuid not null references auth.users(id) on delete cascade,
  movie_id int not null,
  liked boolean not null,
  created_at timestamptz not null default now(),
  primary key (user_id, movie_id)
);

create table if not exists public.watchlist (
  user_id uuid not null references auth.users(id) on delete cascade,
  movie_id int not null,
  added_at timestamptz not null default now(),
  primary key (user_id, movie_id)
);

create table if not exists public.chat_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text,
  created_at timestamptz not null default now()
);

create table if not exists public.chat_messages (
  id bigint generated always as identity primary key,
  session_id uuid not null references public.chat_sessions(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  movies jsonb,
  created_at timestamptz not null default now()
);

-- Auto-create profile on signup
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, display_name)
  values (new.id, coalesce(new.raw_user_meta_data->>'full_name', split_part(new.email, '@', 1)));
  return new;
end; $$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row execute function public.handle_new_user();

-- Row Level Security
alter table public.profiles      enable row level security;
alter table public.user_ratings  enable row level security;
alter table public.feedback      enable row level security;
alter table public.watchlist     enable row level security;
alter table public.chat_sessions enable row level security;
alter table public.chat_messages enable row level security;

drop policy if exists "own profile" on public.profiles;
create policy "own profile"  on public.profiles      for all using (auth.uid() = id)      with check (auth.uid() = id);

drop policy if exists "own ratings" on public.user_ratings;
create policy "own ratings"  on public.user_ratings  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "own feedback" on public.feedback;
create policy "own feedback" on public.feedback      for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "own watchlist" on public.watchlist;
create policy "own watchlist" on public.watchlist    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "own sessions" on public.chat_sessions;
create policy "own sessions" on public.chat_sessions for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "own messages" on public.chat_messages;
create policy "own messages" on public.chat_messages for all
  using (exists (select 1 from public.chat_sessions s where s.id = session_id and s.user_id = auth.uid()))
  with check (exists (select 1 from public.chat_sessions s where s.id = session_id and s.user_id = auth.uid()));
