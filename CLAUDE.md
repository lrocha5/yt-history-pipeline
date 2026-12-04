# Repo instructions for Claude

This repo produces one YouTube episode per day for "The Erased Page" (@erasedpagehistory).
- Channel rules live in `channel/style-guide.md`. Follow them in every script, title and thumbnail.
- Never invent facts, quotes, numbers or sources. When unsure, soften or cut.
- Never add third-party images, footage, music or long copyrighted text. All visuals are generated in `templates/`.
- Keep `channel/topics.yaml` valid YAML; never edit items with status done or failed.
- Test render without network: `python -m pipeline.run --script-file tests/fixtures/sample_script.json --tts dummy --images placeholder --publish none`
- Scripts follow the hero's journey (prompts/outline.md) and must be told visually: 2 to 4 painted shots per narration beat.

- Mandatory V3 creative direction: read `channel/visual-bible.md` before writing, illustrating, narrating, editing or designing thumbnails. It overrides conflicting v2 creative rules. Never approve production placeholders. Opening narration must use a normal speaking voice.
