# Downloading YouTube Videos with a Size Budget (yt-dlp)

Companion to transcript workflows: when the user wants the video *file*
(download, archive, forward, package for delivery), use `yt-dlp` directly.
If they give a size cap (e.g. "under 200MB"), choose formats by reported
size, not resolution blindly.

## Procedure

1. `yt-dlp -F URL` — list formats; https rows show exact FILESIZE.
2. Sum video+audio against the budget. Compatibility-friendly combos:
   - `-f 136+140` — 720p H.264 + AAC ≈ 95MB per ~19min (safe default)
   - `-f 137+140` — 1080p H.264 + AAC (long videos easily exceed 200MB)
   - `-f 18` — 360p muxed, no merge needed
   - AV1 (`398`/`399`) or VP9 (`247`/`248`) rows are 30–50% smaller at
     equal resolution when the target player supports them.
3. `yt-dlp -f <ID+ID> --merge-output-format mp4 -o "%(title).80s [%(id)s].%(ext)s" URL`
4. Verify before delivering: `ffprobe -show_entries format=duration,size`,
   and check the container plays (duration > 0, size matches listing).

## Known failure modes

- **HTTP 403 during download** or "Some formats have been skipped as they
  are missing a URL" — stale yt-dlp vs YouTube's SABR streaming experiment.
  Fix: `brew upgrade yt-dlp` (or `pip3 install -U yt-dlp`; note which
  binary is on PATH — brew's is `/opt/homebrew/bin/yt-dlp`, a pip install
  may shadow it with an older version).
- **After upgrading, "Requested format is not available"** — format IDs
  shift between yt-dlp versions and client strategies. Always re-run `-F`
  after any upgrade instead of reusing old format IDs.
- Delivery platform caps matter: Telegram file upload limit is 2GB, so a
  200MB budget file zips (`zip -0`, video is already compressed) and sends
  natively.
