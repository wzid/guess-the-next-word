-- Pages and results live in a schema the Data API does not expose. Browsers only reach the five functions at the end.
create schema if not exists game;
revoke all on schema game from public;

create table game.days (
  n     integer primary key check (n > 0),
  title text not null,
  page  jsonb not null
);

-- One row per browser per day. "player" is a random id made in the browser: no names, no accounts, no addresses.
create table game.plays (
  day         integer not null references game.days (n),
  player      uuid not null,
  started_at  timestamptz not null default now(),
  finished_at timestamptz,
  score       smallint check (score between 0 and 700),
  shared      boolean not null default false,
  primary key (day, player)
);
create index plays_scores on game.plays (day, score) where score is not null;
create index plays_player on game.plays (player, day);

alter table game.days enable row level security;
alter table game.plays enable row level security;
revoke all on all tables in schema game from public, anon, authenticated;

-- Day 1 is 28 December 2026. Every day starts at midnight Eastern, for everyone, by the database's own clock.
create function game.current_day() returns integer language sql stable set search_path = '' as $$
  select greatest(1, (now() at time zone 'America/New_York')::date - date '2026-12-28' + 1)
$$;

create function game.today() returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('day', game.current_day(), 'start', '2026-12-28',
    'next_in', extract(epoch from (((now() at time zone 'America/New_York')::date + 1)::timestamp at time zone 'America/New_York') - now())::integer)
$$;

-- A page is only handed out once its day has begun. After the last page they start again from the first.
create function game.page(p_day integer) returns jsonb language sql stable security definer set search_path = '' as $$
  select d.page from game.days d
  where p_day between 1 and game.current_day() and d.n = (p_day - 1) % (select max(n) from game.days) + 1
$$;

create function game.start(p_day integer, p_player uuid) returns void language plpgsql security definer set search_path = '' as $$
begin
  if p_player is null or p_day is null or p_day not between 1 and game.current_day() or not exists (select 1 from game.days where n = p_day) then return; end if;
  if (select count(*) from game.plays where day = p_day) >= 20000 then return; end if;   -- keeps a flood from filling a free database
  insert into game.plays (day, player) values (p_day, p_player) on conflict do nothing;
end $$;

-- p_chips is how many chips were on the right word, seven times over. The first result for a day is the one that counts.
create function game.finish(p_day integer, p_player uuid, p_chips integer[]) returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_score integer; v_others integer; v_below integer; v_avg integer;
begin
  if p_day is null or p_day not between 1 and game.current_day() or array_length(p_chips, 1) is distinct from 7 or array_position(p_chips, null) is not null or 0 > any (p_chips) or 5 < any (p_chips) then
    raise exception 'bad result' using errcode = '22023';
  end if;
  perform game.start(p_day, p_player);
  select sum((array[0, 40, 60, 75, 90, 100])[c + 1]) into v_score from unnest(p_chips) c;
  update game.plays set score = v_score, finished_at = now() where day = p_day and player = p_player and score is null;
  select coalesce(score, v_score) into v_score from game.plays where day = p_day and player = p_player;
  select count(*), count(*) filter (where score < v_score), round(avg(score)) into v_others, v_below, v_avg
    from game.plays where day = p_day and score is not null and player <> p_player;
  return jsonb_build_object('others', v_others, 'below', v_below, 'average', v_avg);
end $$;

create function game.shared(p_day integer, p_player uuid) returns void language sql security definer set search_path = '' as $$
  update game.plays set shared = true where day = p_day and player = p_player and score is not null
$$;

-- For Cameron, in the SQL editor: select * from game.stats;
create view game.stats with (security_invoker = true) as
  select p.day, date '2026-12-28' + p.day - 1 as date, count(*) as started, count(p.score) as finished, count(*) filter (where p.shared) as shared,
    round(avg(p.score)) as average_score,
    count(*) filter (where exists (select 1 from game.plays q where q.player = p.player and q.day = p.day + 1)) as back_next_day
  from game.plays p group by p.day order by p.day desc;

revoke all on game.stats from public, anon, authenticated;
revoke all on all functions in schema game from public, anon, authenticated;
grant usage on schema game to anon;
grant execute on function game.today(), game.page(integer), game.start(integer, uuid), game.finish(integer, uuid, integer[]), game.shared(integer, uuid) to anon;

-- What the browser calls.
create function public.nw_today() returns jsonb language sql stable set search_path = '' as $$ select game.today() $$;
create function public.nw_page(p_day integer) returns jsonb language sql stable set search_path = '' as $$ select game.page(p_day) $$;
create function public.nw_start(p_day integer, p_player uuid) returns void language sql set search_path = '' as $$ select game.start(p_day, p_player) $$;
create function public.nw_finish(p_day integer, p_player uuid, p_chips integer[]) returns jsonb language sql set search_path = '' as $$ select game.finish(p_day, p_player, p_chips) $$;
create function public.nw_shared(p_day integer, p_player uuid) returns void language sql set search_path = '' as $$ select game.shared(p_day, p_player) $$;
revoke all on function public.nw_today(), public.nw_page(integer), public.nw_start(integer, uuid), public.nw_finish(integer, uuid, integer[]), public.nw_shared(integer, uuid) from public, authenticated;
grant execute on function public.nw_today(), public.nw_page(integer), public.nw_start(integer, uuid), public.nw_finish(integer, uuid, integer[]), public.nw_shared(integer, uuid) to anon;
