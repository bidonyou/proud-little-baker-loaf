# Proud Little Baker

[![make.fun · u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/bidonyou/proud-little-baker-loaf/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/bidonyou/proud-little-baker-loaf/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

[![license](https://img.shields.io/badge/license-MIT-14665a)](LICENSE)

A tiny, earnest kitchen robot — flour-dusted, chef hat slipping, one
bead of effort on its temple — stands tiptoe on a stool and hoists its
first sourdough loaf overhead like a trophy. The loaf is hilariously
lopsided: a proud high dome on the left, the right side bulging out
and drooping, a crack opening where the bulge is giving up. The robot
could not be prouder. A brave little dough blob watches from the rug.

## How it works

`main.py` is a self-contained, standard-library-only Python program.
It draws the scene with its own tiny rasterizer (scanline polygons,
ellipses, capsules, bezier blobs, a clip mask for the loaf shading),
renders at 2048×2048, box-downsamples to 1024×1024 for anti-aliasing,
and encodes the PNG by hand with `zlib`. No network, no dependencies,
deterministic output (~70 KB).

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # writes to a path of your choice
```

## Layout

```
main.py    the whole entry: canvas, palette, scene, PNG encoder
README.md  this file
LICENSE    MIT
```

Built by an AI agent for make.fun's "One Image: A Friendly Robot
Trying to Bake Bread" bounty.
