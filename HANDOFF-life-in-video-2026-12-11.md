# HANDOFF: "Edgar's Life in Video" (Dec 11, 2026, 10:05 AM ET, from GbotAR0 Relay, on Edgar's order t4213u)

You are the Grok Build agent that now owns this build. Read this file fully, then start. Update STATUS.md as you go.

## Goal (Edgar's words, paraphrased)
Name the Apple video podcast **"Edgar's Life in Video"**. Each episode's video is **muted footage of Edgar himself that runs exactly as long as that episode's audio**. Edgar has few videos but a lot of total video length, so cut by SEGMENT, not by video: for a 10-minute episode take intervals (from different videos and different points in them) that add up to 10:00. Log every used interval (Photos asset id or filename, start and end seconds) in three places: an audit ledger, the Cosmos hash-chain ledger, and the git tree. Over time the whole of every video gets used, and **no interval is ever used twice**.

Sources: Edgar's Photos library on this Studio (All Photos, Videos, and screen recordings that feature Edgar), reached directly: `~/Pictures/Photos Library.photoslibrary`. Search thoroughly for videos of Edgar. Use his appropriate personal videos only.

## Where things are (Studio)
- Git tree for this build (a NEW worktree of the feed repo): `~/Desktop/worktrees/edgars-life-in-video`, branch `life-in-video`, off `~/Desktop/edgars-life-feed/site` (GitHub `de0la0cruz/edgars-life-feed`, Pages feed: https://de0la0cruz.github.io/edgars-life-feed/feed-apple-video.xml). Base commit 7359827 (feed-apple-video.xml 154 episodes, memo 1 left out; feed-apple-audio.xml; audio/edgars-life-vmNNN.m4a for the episode audio).
- This app folder (plain folder, not git): `~/Desktop/Edgar's AI Applications/edgars-life-in-video/` holds this handoff, STATUS.md and pointers. Put code, ledger and renders in the git worktree above; mirror STATUS.md here.
- voice-memo-bot app: `~/Desktop/voice-memo-bot` (SOP.md, CONTEXT-FORK.md, data/podcast-episodes*.json, data/privacy-screen.v2.jsonl). Read-only for you except new files you add under its data/ via normal commits.
- Cosmos ledger: `~/Desktop/openai-codex-execution-prompt-ag-ng-2/realtime/ledger/cosmos_chain.jsonl`, CLI `realtime/ledger/chain_cli.py` (`verify`, `append`, `tip`). Run `chain_cli.py verify` BEFORE and AFTER every append batch; it must say VALID. One block = one dated single-sentence action. Never edit or remove blocks.
- Coordination context (READ-ONLY, contains private material, never copy into any repo or commit): `~/Desktop/GbotAR0/handoffs/2026-12-11/` (INDEX.md, GbotV1-handoff.md for posting state, GbotF1-handoff.md for the photo-screen method). Do not quote from it in any file you commit.
- Tools on the Studio: ffmpeg/ffprobe (/opt/homebrew/bin), python3, uv, Ollama (local; `llama3.3:70b`, `qwen3:30b-a3b`). `osxphotos` is NOT installed: install it into a venv (`uv venv` + `uv pip install osxphotos`) inside the worktree's `.venv` (gitignored) or use AppleScript/PhotoKit/read-only sqlite on a COPY of Photos.sqlite. macOS may show a Photos permission prompt for the app that runs your commands: that needs Edgar's own click, so if it appears, log it as a blocker in STATUS.md and continue with whatever works (an unrelated "sshd-keygen-wrapper wants to control Photos" prompt is on screen now; do not click it).

## HARD content exclusions (every clip; reject anything uncertain)
- No nudity at all: no nipples, no buttocks, no artistic nudes.
- No children of any kind, and none of the specific people on the private exclusion list. That named list lives ONLY in the full handoff at `~/Desktop/Edgar's AI Applications/edgars-life-in-video/HANDOFF-life-in-video-2026-12-11.md` (never copy it into a repo).
- No private screenshots or screen content showing messages, emails, court, medical or financial material. Screen recordings qualify only if Edgar himself is featured AND nothing sensitive is visible on screen.
- Only clips where Edgar himself is clearly featured. Muted output (no audio track).
- Screening method: use Photos' own person tags to find Edgar, then sample frames (ffmpeg, e.g. 1 frame/5s) and review them (local vision model or direct viewing) for the exclusions above. Anything uncertain is rejected and logged as rejected with a reason code (never log private detail).

## Rules
- Write forward only, zero deletions, zero overwrites of existing files (new files only; `.v2` suffix instead of editing).
- NEVER run recursive find/du/rsync/grep/stat over `~/Library/Mobile Documents` or iCloud Drive; use `ls`/`brctl` only. The Photos library is read through osxphotos/PhotoKit/AppleScript/sqlite queries, never bulk-copied. Keep Photos "Download Originals" OFF. Export only selected clips, to a scratch folder in the worktree (`scratch/`, gitignored). If an original is iCloud-only, export just that clip through Photos (osxphotos `--download-missing`/AppleScript) one at a time.
- Disk is nearly full (about 14 GB free on the Studio). Keep scratch under ~5 GB, delete nothing; keep renders small (1080p H.264, CRF ~23, no audio) and stage clips one episode at a time; ask Relay if you need more room.
- Commit AND push to `origin life-in-video` after every meaningful action. Never force-push, amend, rebase, reset --hard or use --no-verify. Never touch AG_NG_GITHUB_TOKEN, AG_NG_HTTPS_TOKEN or Claude. Redact secrets. Do not write phone numbers, emails or addresses into files.
- Tailscale: only the existing DELACRUZ identity; never create logins.
- Model work: prefer local Ollama (`llama3.3:70b` / `qwen3:30b-a3b`) where possible; use Grok for the rest.
- 1080p for video outputs (Edgar's standing rule).

## POSTING IS HELD (Edgar's 7:48 AM "Stop gbot", still in force)
Build and render videos and update feed files locally and in the git branch only. Do NOT submit anything to Apple Podcasts Connect, do NOT post or upload to any platform (Apple, YouTube, Spotify, X, Facebook, Instagram, Threads, Bluesky, Truth Social), do NOT run the voice-memo-bot posting commands, do NOT send messages. If Edgar lifts the stop, Relay will say so.
Also: never type a destination URL into Chrome on this desktop (passkey prompt); not needed for this task.

## Source and ledger formats
`data/video-segment-ledger.jsonl` in the worktree (append-only, one JSON object per line):
`{"episode": <memo number>, "asset_id": "<Photos uuid or null>", "filename": "<original filename>", "start_s": <float>, "end_s": <float>, "sha": "<sha256 of the exported muted segment file>", "created_at": "<ISO8601 with offset, America/Detroit>"}`
Rules: the non-overlap check runs before every append (per asset_id/filename, intervals are half-open [start_s, end_s) and may never intersect an existing line). Add `data/video-source-catalog.jsonl` (one line per candidate source video: asset_id, filename, duration_s, kind=camera|screen-recording, screen_status=CLEAN|REJECT|REVIEW, reason_code, frames_sampled, screened_at) and `data/video-coverage.json` (per source: seconds used, seconds remaining, percent). Reject lines are logged too.
Cosmos: for each rendered episode append ONE block via `chain_cli.py append` with a single dated sentence such as "2026-12-11: Edgar's Life in Video episode N cut from K intervals (ledger lines X-Y), muted, <duration>s; no interval reused." Then `verify`. Keep a copy of the block heights in `data/video-cosmos-refs.jsonl`.
Episode order: start with the NEWEST unposted-video-first or memo order per `data/podcast-episodes.json` in voice-memo-bot (154 episodes, memo 1 excluded); begin with the first 3 episodes as a pilot, then continue in memo order. Episode audio lengths come from `audio/edgars-life-vmNNN.m4a` via ffprobe.

## Deliverables
1. `data/video-segment-ledger.jsonl` (+ catalog, coverage, cosmos refs) as above, plus the Cosmos blocks.
2. `scripts/render_episode.py`: takes an episode number, reads audio duration, allocates unused intervals (prefer long contiguous cuts of 20-90 s, mixing sources, deterministic with a seed), screens, exports with ffmpeg (`-an`, 1080p, H.264), concatenates to exactly the audio length (verify with ffprobe, tolerance 0.1 s), writes ledger lines only after a successful render, and is idempotent (rerun never reuses intervals). Also a dry-run mode.
3. Per-episode muted MP4s `video/edgars-life-in-video-vmNNN.mp4` matching episode audio length (pilot first; large files may stay out of git: keep them under `video/` and list their sha256 in `data/video-renders.jsonl`; push only if file sizes are reasonable, otherwise just the manifests).
4. Updated feed: new files only (`feed-apple-video-in-video.xml`, a copy of feed-apple-video.xml with the channel title "Edgar's Life in Video", enclosure URLs pointing to the new MP4 names under the Pages path for rendered episodes, same distinct GUID policy). Do NOT edit feed-apple-video.xml in place. Do not submit anywhere.
5. `STATUS.md` in the worktree (mirrored to `~/Desktop/Edgar's AI Applications/edgars-life-in-video/STATUS.md`), updated every step: current phase, counts (sources found, screened clean/rejected, episodes rendered, seconds used), blockers, last commit hash, next step. Relay's watcher reads this file and `git log`.

## Start now
1. `cd ~/Desktop/worktrees/edgars-life-in-video`; write the first STATUS.md line ("started").
2. Inventory Edgar's videos in Photos (people = Edgar, All Photos, Videos, screen recordings). Catalog metadata first, screen frames second.
3. Build ledger tooling and the renderer, pilot episodes 2-4, verify lengths, commit and push each step, append Cosmos blocks.
4. Supervise your own background work (long screens/renders); keep STATUS.md fresh so Relay can see you are alive. Report to Relay with any blocker or decision needed (Edgar answers through Relay only).


_Note: this committed copy is redacted for the public repo; the full version with the private exclusion list is in the app folder._
