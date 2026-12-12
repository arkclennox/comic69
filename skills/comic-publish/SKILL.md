---
name: comic-publish
description: Publish a finished comic69 chapter to the Mangaters comic reader through its agent API, or to another target (folder, CBZ, a plugin). Use when the user wants a chapter (or a translation) online or packaged.
---

# Publish a chapter

Publishing is visible to readers: confirm with the user first, and try `--dry-run`.

## Mangaters (default target)

Set two environment variables (in a git-ignored `.env`, never in files you commit):

```bash
MANGATERS_URL=https://your-mangaters-site.example   # site origin
MANGATERS_API_KEY=...                               # the site's AGENT_API_KEY
```

```bash
comic69 publish -c 1 --dry-run              # shows what would be sent
comic69 publish -c 1                        # comic's own language
comic69 publish -c 1 --lang en              # a translation, as its own comic "<id>-en"
comic69 publish -c 1 --replace              # overwrite an already published chapter
comic69 publish -c 1 --draft                # upload pages but keep the chapter hidden
comic69 publish -c 1 --cover --update-meta  # also push the cover and comic.yaml metadata
```

What happens: the comic is created if missing (slug = `comic.yaml` `id`, metadata from
comic.yaml, cover uploaded on creation), the chapter is created as a draft, pages are rendered
(WebP by default) and uploaded in order, then the chapter is published. The API is described at
`<MANGATERS_URL>/api/v1/openapi.json`. Mangaters has no language field yet, so each translation
is published as a separate comic with a `-<lang>` suffix and the title from
`translations.<lang>.title` (set `publish.id_suffix_per_language: false` or `--comic-id` to change).

`type` must be Manhwa, Manga or Manhua, `status` Ongoing or Completed, and `genres` must be from the
site's list; the server rejects other values with a clear error.

## Other targets

```bash
comic69 publish -c 1 --target folder        # publish/<id>/chapter-001/ + metadata.json
comic69 publish -c 1 --target cbz           # publish/<id>-ch001.cbz
```

Set the default in `comic.yaml`: `publish: {target: mangaters, format: webp}`.
New targets are small Python classes with a `publish()` method registered via
`comic69.targets.register_target`, loaded through `COMIC69_PLUGINS` (see README).
