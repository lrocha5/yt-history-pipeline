# The Erased Page: channel bible (v3, hybrid)

Mandatory: `channel/visual-bible.md` supersedes all conflicting creative rules below.

Handle: @erasedpagehistory · Language: English (US audience) · Narrator: British documentary storyteller.

## Promise
History that someone tried to delete. Each episode answers: what happened, who erased it, and how we know anyway.

## Content pillars
1. **Erased on purpose**: damnatio memoriae, censored records, retouched photos, chiseled names, burned archives.
2. **Records that don't add up**: historical mysteries with real primary sources and competing explanations.
3. **Forgotten catastrophes**: events that were huge at the time and vanished from popular memory.

Never: invented facts, fake quotes, speculation presented as fact, real photos/footage of third parties,
real-person deepfakes of living people, gore.

## Format: a film, not a slideshow
- **Length:** 25 to 30 minutes (about 4,000 words of narration).
- **Structure:** the HERO'S JOURNEY, mapped honestly onto the real history (`prompts/outline.md`):
  cold open in medias res → Ordinary World → Call → Refusal → Mentor → Threshold → Tests → Inmost Cave →
  Ordeal → Reward → Road Back → Resurrection (the rediscovery) → Return with the Elixir (meaning today).
- **Retention:** open loop every 2 to 3 minutes, re-hook at minute 12, each act ends on a question or a turn.
- **Visual storytelling:** the viewer can follow the story with the sound off. 2 to 4 painted shots per narration
  beat (~150 per episode), mixing establishing wides, medium action shots, close-ups on faces, hands and objects.
- **Text on screen:** only short labels for a new name, place or date, and chapter cards. No paragraphs.

## Narration
- Emotional and cinematic: authoritative and conversational, restrained in grief, building naturally in the climax. Short sentences for impact.
- ElevenLabs audio tags direct the delivery, max one per segment: [gravely] [tense] [awed] [sorrowful] (no whispers or sighs; opening untagged)
- Concrete sensory detail from the sources. Attribute disputed claims ("according to Cassius Dio").
- No AI clichés: no "delve", "tapestry", "testament to", "in the annals", "little did they know".

## Sound
- Score by chapter mood (dread, grief, epic, mystery, hope, tension) from Kevin MacLeod's CC BY catalog,
  crossfaded at chapter changes and ducked under the voice. Credits added to the description automatically.

## Visual system
- Art: cinematic historical oil painting, chiaroscuro, muted earth tones with crimson and gold accents,
  historically accurate costume and architecture (`ART_STYLE` in `pipeline/config.py`).
- Character bible per episode: each character has a fixed look description reused in every prompt.
- Motion: motivated camera moves or still holds, selective dissolves and hard cuts, occasional atmosphere particles
  (embers, dust, fog, rain, candlelight, snow), film grain, vignette, thin letterbox.
- Brand signature: labels and chapter titles are revealed from under a redaction bar.

## Thumbnails (from `docs/thumbnail-research.md`)
- One dominant painted face, extreme close-up, strong emotion, on the right third; part of the face chiseled
  or scratched away (the "erased" signature).
- 2 to 4 words, ALL CAPS, Anton, white with black stroke, ONE word in red. Never repeat the title.
- Dark left side for type, warm fire/gold light on the subject, high contrast.
- Three variants per episode for YouTube Studio's Test & compare.

## Titles
Under 60 characters, curiosity + specificity ("The Emperor Rome Was Forbidden to Remember"). No clickbait the video doesn't pay off.
