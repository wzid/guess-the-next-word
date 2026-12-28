-- The database now runs the game one word at a time: a word is only revealed once a bet on it has been stored.
alter table game.plays add column bets jsonb not null default '[]' check (jsonb_typeof(bets) = 'array');

-- What a player may see after these bets: the text up to the next gap, the words already played, and the next five choices without the answer.
create function game.view(p_page jsonb, p_bets jsonb) returns jsonb language sql immutable set search_path = '' as $$
  with s as (select jsonb_array_length(p_bets) as k, p_page -> 'bets' -> jsonb_array_length(p_bets) as nxt)
  select jsonb_build_object('title', p_page -> 'title', 'author', p_page -> 'author', 'year', p_page -> 'year', 'mine', p_bets,
    'text', case when s.k >= 7 then p_page -> 'text' else (
      select jsonb_agg(case when x.i - 1 < (s.nxt ->> 'p')::int then to_jsonb(x.v) else to_jsonb(left(x.v, (s.nxt ->> 'a')::int)) end order by x.i)
      from jsonb_array_elements_text(p_page -> 'text') with ordinality x(v, i) where x.i - 1 <= (s.nxt ->> 'p')::int) end,
    'bets', (select coalesce(jsonb_agg(x.v order by x.i), '[]') from jsonb_array_elements(p_page -> 'bets') with ordinality x(v, i) where x.i <= s.k)
      || case when s.k >= 7 then '[]'::jsonb else jsonb_build_array(s.nxt - 't' - 'm' - 'b') end)
  from s
$$;

create function game.page_of(p_day integer) returns jsonb language sql stable set search_path = '' as $$
  select d.page from game.days d where p_day between 1 and game.current_day() and d.n = (p_day - 1) % (select max(n) from game.days) + 1
$$;

create function game.score_of(p_page jsonb, p_bets jsonb) returns integer language sql immutable set search_path = '' as $$
  select sum((array[0, 40, 60, 75, 90, 100])[(p_bets -> (x.i - 1)::int ->> (x.v ->> 't')::int)::int + 1])::int from jsonb_array_elements(p_page -> 'bets') with ordinality x(v, i)
$$;

-- Start a day or carry on with it. p_old lets results from the first morning, before the database kept bets, come along; it only works for day 1.
create function game.open(p_day integer, p_player uuid, p_old integer[] default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_page jsonb := game.page_of(p_day); v_bets jsonb;
begin
  if v_page is null or p_player is null then return null; end if;
  if not exists (select 1 from game.plays where day = p_day and player = p_player) then
    if (select count(*) from game.plays where day = p_day) >= 50000 then raise exception 'full today' using errcode = '53400'; end if;   -- a flood can't fill a free database
    insert into game.plays (day, player) values (p_day, p_player) on conflict do nothing;
  end if;
  select bets into v_bets from game.plays where day = p_day and player = p_player for update;
  if p_day = 1 and v_bets = '[]' and array_length(p_old, 1) = 7 and array_position(p_old, null) is null and 0 <= all (p_old) and 5 >= all (p_old) then
    select jsonb_agg((select jsonb_agg(case when w = t then n when w = (t + 1) % 5 then 5 - n else 0 end order by w) from generate_series(0, 4) w) order by i) into v_bets
      from (select x.i, (x.v ->> 't')::int as t, p_old[x.i] as n from jsonb_array_elements(v_page -> 'bets') with ordinality x(v, i)) q;
    update game.plays set bets = v_bets, score = coalesce(score, game.score_of(v_page, v_bets)), finished_at = coalesce(finished_at, now()) where day = p_day and player = p_player;
  end if;
  return game.view(v_page, v_bets);
end $$;

-- Bet on word p_word (0 to 6). A bet can't be changed; sending the same word again just returns where things stand.
create function game.bet(p_day integer, p_player uuid, p_word integer, p_chips integer[]) returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_page jsonb := game.page_of(p_day); v_bets jsonb; v_k integer;
begin
  select bets into v_bets from game.plays where day = p_day and player = p_player for update;
  if v_page is null or v_bets is null then raise exception 'no such game' using errcode = '22023'; end if;
  v_k := jsonb_array_length(v_bets);
  if p_word between 0 and v_k - 1 then return game.view(v_page, v_bets); end if;
  if p_word is distinct from v_k or v_k >= 7 or array_length(p_chips, 1) is distinct from 5 or array_position(p_chips, null) is not null or 0 > any (p_chips) or 5 < any (p_chips) or (select sum(c) from unnest(p_chips) c) <> 5 then
    raise exception 'bad bet' using errcode = '22023';
  end if;
  v_bets := v_bets || jsonb_build_array(to_jsonb(p_chips));
  update game.plays set bets = v_bets, score = case when v_k = 6 then game.score_of(v_page, v_bets) end, finished_at = case when v_k = 6 then now() end where day = p_day and player = p_player;
  return game.view(v_page, v_bets);
end $$;

create function game.standing(p_day integer, p_player uuid) returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('others', count(*), 'below', count(*) filter (where p.score < me.score), 'average', round(avg(p.score)))
  from (select score from game.plays where day = p_day and player = p_player and score is not null) me left join game.plays p on p.day = p_day and p.score is not null and p.player <> p_player
  where p.day is not null
$$;

revoke all on function game.view(jsonb, jsonb), game.page_of(integer), game.score_of(jsonb, jsonb), game.open(integer, uuid, integer[]), game.bet(integer, uuid, integer, integer[]), game.standing(integer, uuid) from public, anon, authenticated;
grant execute on function game.open(integer, uuid, integer[]), game.bet(integer, uuid, integer, integer[]), game.standing(integer, uuid) to anon;

create function public.nw_open(p_day integer, p_player uuid, p_old integer[] default null) returns jsonb language sql set search_path = '' as $$ select game.open(p_day, p_player, p_old) $$;
create function public.nw_bet(p_day integer, p_player uuid, p_word integer, p_chips integer[]) returns jsonb language sql set search_path = '' as $$ select game.bet(p_day, p_player, p_word, p_chips) $$;
create function public.nw_standing(p_day integer, p_player uuid) returns jsonb language sql stable set search_path = '' as $$ select game.standing(p_day, p_player) $$;
revoke all on function public.nw_open(integer, uuid, integer[]), public.nw_bet(integer, uuid, integer, integer[]), public.nw_standing(integer, uuid) from public, authenticated;
grant execute on function public.nw_open(integer, uuid, integer[]), public.nw_bet(integer, uuid, integer, integer[]), public.nw_standing(integer, uuid) to anon;
