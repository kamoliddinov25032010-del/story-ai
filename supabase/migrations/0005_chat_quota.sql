-- AI chat (/chat) in the bot: a daily quota per plan. The plan check allows free, pro and business only.
alter table public.usage_limits drop constraint if exists usage_limits_feature_check;
alter table public.usage_limits add constraint usage_limits_feature_check
  check (feature in ('ideas','text','image','video_search','reel','saved_items','history_days','chat'));

insert into public.usage_limits (plan, feature, period, limit_value) values
  ('free','chat','day',5), ('pro','chat','day',50), ('business','chat','day',150)
on conflict (plan, feature) do update set limit_value = excluded.limit_value;
