-- These handed over a page with its answers, or took a score on trust. nw_open, nw_bet and nw_standing replace them.
drop function public.nw_page(integer);
drop function public.nw_start(integer, uuid);
drop function public.nw_finish(integer, uuid, integer[]);
drop function game.finish(integer, uuid, integer[]);
drop function game.start(integer, uuid);
drop function game.page(integer);
