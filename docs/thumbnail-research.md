# Thumbnail research (December 2026)

Method: YouTube searches for the channel's niche ("roman emperor erased from history", "damnatio memoriae",
"caracalla geta", "history someone tried to erase", "fall of rome documentary", "ancient mysteries documentary"),
then a side-by-side review of the 16 best-performing long-form thumbnails (39K to 11M views).

| Channel / video | Views | What the thumbnail does |
|---|---|---|
| Historically, The ENTIRE History of Rome | 11M | Consistent cartoon mascot, crowded Roman scene, no text |
| Secret Origins, Antarctica | 11M | Huge menacing face right, 2-line ALL CAPS text left, cold palette |
| Uncharted Mysteries, 4+ Hours | 6.1M | Moody ruins in fog, elegant serif title |
| Rome Unscrolled, Ancient Rome daily life | 2.7M | Cartoon character close-up, 2-word yellow caps text |
| Buried Signal, Strangest Constructions | 1.9M | Ruin + expressive face, quote text in caps |
| Fire of Learning, Fall of Rome | 1.6M | Marble bust right, big serif title left |
| Beyond the History, Ancient Mysteries | 1.4M | Painted creature face close-up, artifact, no text |
| Ciência Todo Dia, Erase someone from history | 787K | **Person with the face blanked out** + 2-line caps text |
| Forgotten Empires, Greatest Empire Died | 616K | Roman helmet with fire glow, gold serif text |
| Unveiled History, Prussia | 403K | Map + portrait, red box "ERASED ON PURPOSE" |
| History Tea Time, Gladiator II emperors | 239K | Real faces + coin grid, question label |
| Para Bellum, Elagabalus | 169K | Painted emperor, "THE MOST **DEPRAVED** EMPEROR" with one red word |
| SPQR Historian, Caracalla | 161K | Statue face close-up + name plate |
| History Profiles, Caracalla & Geta | 84K | Two faces in conflict, classical type |
| Histanimation, Akhenaten | 39K | Giant carved face, "WHY THEY ERASED HIM" in yellow caps |

## Patterns that repeat in the winners
1. **One dominant face or figure**, big, often on the right, lit dramatically (8 of 16).
2. **2 to 4 words**, ALL CAPS, heavy condensed type with stroke/shadow, **one accent word in red or yellow** (9 of 16).
3. **Warm fire/gold light vs. dark background** for Rome/ancient topics; cold palettes for mystery.
4. **The erased-face idea works**: the blanked face (787K) and "ERASED" wording (403K, 39K) are strong curiosity hooks.
5. Painted/illustrated art performs as well as photos in this niche (Para Bellum, Beyond the History, Histanimation).
6. Nothing busy: no more than 2 visual elements plus text.

## Our formula (implemented in `pipeline/render.py` + `templates/thumbnail.css`)
- Painted extreme close-up of the protagonist on the right third, **face partly chiseled away**.
- Left 40% darkened; text in Anton, white with black stroke, accent word in red (#E8322E).
- Small red bar + "THE ERASED PAGE" for brand recognition.
- 3 variants (front light, low angle with fire, profile in a beam of light) for Test & compare.
