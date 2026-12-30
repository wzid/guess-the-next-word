-- Pin selected future calendar days to private content rows without changing
-- any day a player has already seen. Only database administrators can write it.
create table game.schedule (
  day integer primary key check (day > 0),
  page_n integer not null references game.days(n)
);
alter table game.schedule enable row level security;
revoke all on game.schedule from public, anon, authenticated;

create or replace function game.page_of(p_day integer) returns jsonb language sql stable set search_path = '' as $$
  select coalesce(
    (select d.page from game.schedule s join game.days d on d.n = s.page_n where s.day = p_day),
    (select d.page from game.days d where d.n = (p_day - 1) % (select max(n) from game.days) + 1)
  )
  where p_day between 1 and game.current_day()
$$;
