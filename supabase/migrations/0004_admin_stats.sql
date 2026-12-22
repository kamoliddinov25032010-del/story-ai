-- One round trip for the admin dashboard numbers. Service-role only.
create or replace function public.admin_stats() returns jsonb
language sql stable security definer set search_path = public as $$
  select jsonb_build_object(
    'total_users',            (select count(*) from users),
    'new_users_24h',          (select count(*) from users where created_at > now() - interval '24 hours'),
    'new_users_7d',           (select count(*) from users where created_at > now() - interval '7 days'),
    'active_users_24h',       (select count(*) from users where last_seen_at > now() - interval '24 hours'),
    'jobs_by_status_7d',      coalesce((select jsonb_object_agg(status, c)
                                        from (select status, count(*) c from generation_jobs
                                              where created_at > now() - interval '7 days' group by status) s), '{}'::jsonb),
    'ai_cost_micro_usd_30d',  coalesce((select sum(cost_micro_usd) from generation_jobs
                                        where status = 'succeeded' and created_at > now() - interval '30 days'), 0),
    'revenue_minor_30d',      coalesce((select sum(amount_minor) from payments
                                        where status = 'verified' and verified_at > now() - interval '30 days'), 0)
  );
$$;
revoke all on function public.admin_stats() from public, anon, authenticated;
grant execute on function public.admin_stats() to service_role;
