# Changelog

**Current version:** 0.3.1  
**Last updated:** 2026-12-06T19:11:50Z  

---

## [0.3.1] - 2026-12-06

**PR:** #100  

**Bug fixes**
- Answers to the agent's questions are no longer lost from the activity log
- Project files are read and replaced safely while another program is saving them

---

## [0.3.0] - 2026-12-06

**PR:** #97  

**New features**
- Agent edits show up live in the open app window
- The agent can ask you a question as a card in the app
- Shorts list in the app, including ones the agent made
- Clips ranked by how good a short they make
- Clip folder found automatically from SteelSeries GG
- Connect YouTube with one button, no files to set up
- Channel name on the overlay filled in from your YouTube account
- Trending song charts with offline fallback
- Better beat, downbeat and drop-section detection
- Scene change and game audio analysis for highlights
- Sway and punch-in effects for 9:16 edits
- Title and hashtag suggestions
- Analyze songs before choosing one
- Upload resumes and retries on network errors
- Windows app builds published as releases

**Bug fixes**
- Edits from the app and the agent no longer overwrite each other
- Preview no longer shows a black screen
- Edit length now matches the length you set
- webm and m4a songs now load
- A broken settings file is kept and reported instead of overwritten
- Title suggestions no longer change your project
- Project files read safely while being saved on Windows

**Improvements**
- Modern look with a consistent design and icons
- Video preview player and trim range slider
- Dark theme
- Smaller Windows download

**Documentation**
- README with demo, screenshots and English section
- Contributing guide and bug report form

**Other**
- Security policy and automatic dependency updates

---

## [0.2.0] - 2026-12-06

**PR:** #56  

**New features**
- Turn a game clip into a 9:16 short synced to a song's beat drop
- Read kill and death moments from SteelSeries GG clips
- Three edit styles: drop sync, near-death comeback, speed-ramp POG
- Title and style suggestions based on what happens in the clip
- Channel overlay with your own handle and layout
- Desktop app with preview and simple sliders for quick fixes
- Full control from the command line and from AI agents (MCP)
- Agent requests, suggestion cards, activity log and undo in the app
- Trending song suggestions for shorts
- YouTube upload, private by default
- Windows app that runs without installing ffmpeg

**Bug fixes**
- A chosen style is no longer replaced by the suggested one

**Documentation**
- Agent guide, agent skill and open-source harvest guide

**Other**
- Project setup: versioning, release workflow, issue templates, MIT license

---

