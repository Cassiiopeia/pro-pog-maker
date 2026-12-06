---
name: pro-pog-maker
description: Turn a game clip (SteelSeries GG Moments etc.) into a beat-drop synced 9:16 YouTube Short with the PRO-POG-MAKER MCP/CLI, with the human choosing music/style/title and the agent doing the rest. Use for "make a short from this clip", "쇼츠 만들어줘", "음악 다시 맞춰줘", "쇼츠 업로드".
---

# pro-pog-maker

Human decides (music, style, title, going public); agent does everything else. State is one project file shared with the UI.

## Connect
MCP: `claude mcp add pro-pog-maker -- python -m pro_pog_maker.agent.mcp_server`
CLI fallback: `pro-pog-maker <command>` (same names; prints JSON). Docs: `docs/agent.md`.

## YouTube connection
The user never handles JSON files or the Google Cloud Console.
- `youtube_status` (CLI `auth youtube --status`). `connected` → done. `ready` and not connected → `youtube_connect` (CLI `auth youtube`): tell the human in one line "a browser opens: pick your YouTube account and press Allow (Continue on the unverified-app warning)".
- `ready: false` (no OAuth client in this build or config dir) → **you** set it up by driving the browser, following `scripts/setup_youtube_oauth.md`. Ask the human only for what only a human can do (Google sign-in, 2-step code, terms, account pick), one line each, at that moment. Never take their password or codes; never print the client secret.

## Procedure
1. **Get the clip location** (file or folder) from the user. Folder → `scan_clips` and let them pick.
2. `create_project`, then `recommend_music` and `search_music` (mood: montage/kick/phonk/trending). **Show candidates to the human and let them choose**; never pick for them. Offer `fetch_music(url)` or a local file.
3. `set_fields music.path`, then `auto_edit`. Report style recommendation, length (25–38 s is best), drop sync error.
4. **Wait for human tweaks** in the UI (volume, trim, length, style). Poll `get_pending_requests`; the UI updates live.
5. When asked to re-sync: `resync`. Locked (human) values are kept; check `kept_locked`. Then `complete_request`. Use `suggest` for ideas instead of overriding.
6. `render` (use `preview=true` first), then confirm title/description (`suggest_titles`, `pick_title`, `set_fields upload.*`).
7. **Ask the human to confirm** before upload. `upload_short` defaults to dry-run + private; public only with `confirm_public=true` after explicit human approval.

## Rules
- Never overwrite a locked path; use `suggest` or ask. Use `undo` to revert your own mistakes.
- Never download or bundle copyrighted music unprompted; only a track the human chose.
- Never print or store OAuth tokens or the OAuth client secret (they live only in the config dir and the Actions secret).
