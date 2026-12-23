# model/

The 3D model of Guild's Lake, the 1905 exposition and the city around it, used as an index of the stories: it opens
on 1905 with a pin for each story or page, and the airship flies its loop whenever the date is 1905, with Baldwin's captive balloon going up and down on its cable beside the Air-Ships House (flight.js, Balloon). Plan:
`INDEX_PLAN.md`. Engine design: `portland-base/ENGINE_PLAN.md` (in the research workspace, not this repo).

| Path | What it is |
|---|---|
| `pins.json` | the index: one pin per story or page (label, place, view, page link, more views for its card); `start` is the opening view |
| `scene.schema.json` | scene state v1: date, terrain period, layers, detail, camera (EPSG:2913 ft, NAVD88 ft), highlights by base id |
| `scenes/*.json`, `scenes/index.json` | the views the pins and their cards open |
| `data/` | engine tiles, copied from `portland-base/out/engine/data` when publishing (content-hashed names; only changed files are committed) |
| `data/detail-<id>-*.bin` | detailed models of single fair buildings (manifest layer `fair_detail`: a GLB, packed and deflated, with its place and turn), drawn in 1905 in place of the building's block. They load after the first view, six at a time; the plain block stands until its model is in |
| `data/fair-pieces-*.json` | what lights and is named under the pointer inside those models: single buildings, statues and other parts (manifest `fair_detail.pieces`), outlines in ft from the origin |
| `unpack_glb.js` | turns a packed model back into a GLB. A copy of `scripts/unpack_glb.js` in the fair model's own repository, where `pack_glb.py` packs them: the two must match |
| `engine.js`, `flight.js`, `index.html` (the model), `loop.html` (the airship loop a story page embeds) | the engine; the pages import the scripts with a version tag (`?v=...`): change it in every page whenever the scripts change, or browsers keep the old copy |

Links into the model: `index.html#pin-<id>` opens a pin and its card, `#pin-<id>/<scene>` one of the card's views,
`#scene-<id>` a single view. A story page links to its pin when `pins.json` names the story (`"story": "<folder>"`,
see `scripts/build_stories.py`).

The step-through narratives (narrative.html and its narrative files) were retired and deleted on 2026-11-28 in favour of
the pins.
