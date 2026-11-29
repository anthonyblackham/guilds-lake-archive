# The model as an index for the stories (plan, 2026-11-28)

Agreed with the user in conversation: the model page stops being a list of scenes and becomes a map of the stories.

## What the reader sees
- **Opens on one overview in 1905**: the fairgrounds and full lake, the hills behind Willamette Heights, downtown.
  No scene list.
- **Pins** stand in the 3D view, each with a label:
  - Lewis and Clark Exposition -> fair/ (and the Official Ground Plan)
  - Aeronautic Concourse: Over Portland by Airship -> stories/airship/
  - Lafe Pence and the Scotch Nubbin -> stories/pence/ (one pin per story: the pin stands on the Nubbin, and its
    card lists the story's places, the Macleay Park flume, the canal and the spoil route, each flying the camera there)
  - Guild's Lake before the fill -> topography/ (the lake is what the surveys mapped)
  - Westover Terraces: pin added 2026-11-28 (story written), scenes westover-hill-1909, westover-cut, westover-today.
- **Tap a pin**: the camera flies there, the date slider jumps to the story's year, and a small card shows the title,
  one line and "Read the story".
- **The airship flies its loop** in the default view while the date is 1905, as a bit of life in the scene. It does
  not move the camera. Tapping the airship opens the same card as the Concourse pin; the card has Follow and Gondola
  to ride along. The route line shows faintly while it flies.
- **The historic topography page has no pin of its own** (it covers the whole area): besides the Guild's Lake pin, an
  "About these surveys" link under the legend goes to topography/ whenever the ground shown is the old ground
  (Elevation at 1902-05, or Cut & fill).
- **Macleay Park footprint**: the original 1897 gift (107.78 ac, Olmsted #2640 plan 9 tract 1 matched to the
  Multnomah taxlots; lewis-clark-1905/qgis/terrain/macleay_park_1897_2913.geojson, already used by the Pence ch. 3
  map) drawn on the ground as a green outline with a light tint and a "Macleay Park" label, from 1897 on. It sits in
  the base's `grounds` layer (portland-base build_base.py, kind "park", date_from 1897) and shows with the
  "Fence & ways" layer, renamed "Grounds & parks". The flume runs through it, so the Pence card's "Macleay Park
  flume" place shows both.
- **Kept as they are**: date slider, ground maps (1925/1948/2025 aerials, Sanborn, streets, cut and fill), layers,
  tap a building to name it.

## What goes
- The scene list in the panel. Scene files stay as the camera views the pins fly to (`scenes/*.json`).
- The step-through narratives (narrative.html, narratives/airship-1905.json, stories/pence/narrative.json) are
  retired. The Pence story's "Follow this story in the 3D model" link becomes "See it in the model", opening the
  model at the Pence pin (index.html#pin-pence). build_stories.py: link when the story is in the pin list, not when a
  narrative.json exists.
- The airship story keeps its embedded loop (model/loop.html) in chapter 4, and its "Explore the model" link goes to
  #pin-airship.

## Build steps
1. `pins.json`: id, label, xy (EPSG:2913), year, scene (camera view), page link, one line, and optional places
   (label + scene) for the card. Concourse at the route
   layer's launch point.
2. Pins in engine.js: a label sprite on a thin post, scaled with distance, clickable; hidden below a zoom where they
   would crowd.
3. index.html: open on the 1905 overview, drop the scene list, add the card; `#pin-<id>` in the address opens that
   pin.
4. Airship in the default view: reuse flight.js with the loop from loop.html, no camera control unless Follow; pause
   when the date is not 1905 or the tab is hidden.
5. Macleay Park: add to the base grounds layer, re-export the engine data, draw kind "park" in the engine.
6. Retire the narratives; update the Pence and airship story links; rebuild the stories.
7. Check in the preview (desktop and phone width), then the user reviews before anything is published.
