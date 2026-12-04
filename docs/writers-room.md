# The Erased Page writers’ room

Claude Code drafts and rewrites; Dot independently checks the work, works through any disputed claims and approves the exact production script. A model's self-review is not a second editor. This staged workflow never renders or publishes. The channel's existing owner approvals still apply.

1. **Research before writing.** Start with the surviving object, document or testimony. For each central claim record the supporting passage, object record or page, dated where possible. Separate direct evidence, accounts written later, and modern interpretation. Research why an apparent certainty may be wrong. Write for the established English-language audience.
2. **Claude’s draft.** Open with a concrete contradiction, why it matters and a question the episode can answer. Every scene should change the viewer’s understanding. Introduce people by what they did before listing titles; do not force a hero's-journey beat into thin evidence. Let the evidence carry the tension. Write spoken English; avoid stock trailer lines and invented dialogue.
3. **Dot’s editorial cut.** Independently verify the hook, motive, chronology, strongest claims, quotations and ending. Spot-check institutions and source passages. Read the cold open aloud and follow the story without looking at the scene labels. Mark each change with a zero-based segment index, a specific replacement goal and source links if factual. Prioritize a small set of changes that materially improve the script.
4. **Claude’s revision.** Commit the exact draft to `editorial/inbox/<topic>/script.json` and the notes to `editorial/inbox/<topic>/review.json` on the staging branch. The workflow uses the project's existing Claude Code integration to return bounded narration replacements and a response. No images, voice, thumbnails or video are generated here.
5. **Dot’s approval.** Compare the revised segments with the evidence, re-read each edit in context, check pacing against the 25–30 minute goal and confirm all blockers are closed. If the evidence is missing, soften or cut the claim rather than cycling through more prose. Only promote a reviewed script to the episode's normal production and approval flow. If it changed an already-built preview, rebuild that preview before presenting the approval.

## Handoff format

```json
{"draft_sha256":"SHA256 of the exact script.json bytes","notes":[{"segment":0,"priority":"must","request":"Open on the surviving object and move the setup into the next beat.","sources":[]}]}
```

Use priority `must` for factual/meaningful structural fixes and `should` for improvements. The script uses existing segment and shot structure. If the revision needs new claims, new sources or different shots, write and verify that change explicitly before production. Do not record credentials or private account details in this public repository.
