-- Mixed days retain the existing private page format and reveal rules. Card
-- metadata is sent only for the current and already played rounds.
create or replace function game.view(p_page jsonb, p_bets jsonb) returns jsonb language sql immutable set search_path = '' as $$
  with s as (select jsonb_array_length(p_bets) as k, p_page -> 'bets' -> jsonb_array_length(p_bets) as nxt)
  select jsonb_build_object(
    'title', p_page -> 'title', 'author', p_page -> 'author', 'year', p_page -> 'year',
    'kind', p_page -> 'kind', 'ai', p_page -> 'ai',
    'cards', case when p_page ->> 'kind' = 'mixed' then
      (select jsonb_agg(x.v order by x.i) from jsonb_array_elements(p_page -> 'cards') with ordinality x(v, i) where x.i <= least(s.k + 1, 7))
      else null end,
    'mine', p_bets,
    'text', case when s.k >= 7 then p_page -> 'text' else (
      select jsonb_agg(case when x.i - 1 < (s.nxt ->> 'p')::int then to_jsonb(x.v) else to_jsonb(left(x.v, (s.nxt ->> 'a')::int)) end order by x.i)
      from jsonb_array_elements_text(p_page -> 'text') with ordinality x(v, i) where x.i - 1 <= (s.nxt ->> 'p')::int) end,
    'bets', (select coalesce(jsonb_agg(x.v order by x.i), '[]') from jsonb_array_elements(p_page -> 'bets') with ordinality x(v, i) where x.i <= s.k)
      || case when s.k >= 7 then '[]'::jsonb else jsonb_build_array(s.nxt - 't' - 'm' - 'b') end)
  from s
$$;
