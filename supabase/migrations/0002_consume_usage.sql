-- Atomic quota consumption.
-- The advisory lock serialises concurrent requests for the same user+feature, so
-- two simultaneous requests can never both pass a "used < limit" check.
-- Callable only with the service-role key (revoked from everyone else).

create or replace function public.consume_usage(
  p_user         uuid,
  p_feature      text,
  p_limit        integer,
  p_period_start timestamptz
) returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
  v_used integer;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_user::text || ':' || p_feature, 0));

  select coalesce(-sum(delta), 0) into v_used
  from public.usage_transactions
  where user_id = p_user
    and feature = p_feature
    and reason in ('generation', 'refund')
    and created_at >= p_period_start;

  if v_used >= p_limit then
    return false;
  end if;

  insert into public.usage_transactions (user_id, feature, delta, reason)
  values (p_user, p_feature, -1, 'generation');
  return true;
end $$;

revoke all on function public.consume_usage(uuid, text, integer, timestamptz) from public, anon, authenticated;
grant execute on function public.consume_usage(uuid, text, integer, timestamptz) to service_role;
