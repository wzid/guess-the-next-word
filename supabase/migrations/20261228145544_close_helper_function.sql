-- Supabase adds this helper to new projects. It turns on row level security for new tables by itself, so nobody needs to call it.
do $$ begin
  if to_regprocedure('public.rls_auto_enable()') is not null then
    revoke execute on function public.rls_auto_enable() from public, anon, authenticated;
  end if;
end $$;
