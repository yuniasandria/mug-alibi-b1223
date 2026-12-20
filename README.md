# Caught Red-Handed: The Guilty Cat

A single wordless 1024x1024 PNG, rendered deterministically by `main.py`
using only the Python standard library (`math`, `os`, `struct`, `zlib`).

## The scene

A large orange cat sits bolt upright on a morning kitchen counter, frozen
mid-crime. One front paw still hovers over the coffee mug it has just
knocked onto its side. Coffee pools across the counter, steam curling up,
and a trail of brown paw prints marches from the spill straight to the
cat's other, visibly wet paw. Its tail curls around the front in a failed
attempt to cover one last print.

The face does the lying: ears flattened sideways, brows slanted, huge
green eyes glancing sideways at the viewer under heavy lids, a tight
lopsided mouth with one tiny fang, drooping whiskers, and nervous sweat
drops flying off its forehead. Supporting props stay quiet: a fallen
spoon, damp papers at the counter's edge, a slightly tilted plant, and
warm window light slanting across the scene.

There is no text, lettering, number, or logo anywhere in the image, and
no humans or other animals — one cat, one mug, one obvious alibi failure,
readable in a second.

## Rendering

Layered gradient shading, soft shadows, glossy coffee reflections, fur
stripes and strokes, and eye highlights give the flat shapes a rounded,
illustrated 3D feel. The program writes the PNG to the path in the
`ENTRY_OUT` environment variable when set, otherwise to
`/output/entry.png`, creating the parent directory if needed.
