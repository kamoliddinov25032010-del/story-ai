-- Private bucket for generated media. No storage policies are created on purpose:
-- only the backend (service-role key) can read/write; users receive short-lived
-- signed URLs for their own files.
insert into storage.buckets (id, name, public)
values ('story-ai-private', 'story-ai-private', false)
on conflict (id) do nothing;
