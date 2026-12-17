# One Image: A Friendly Robot Trying to Bake Bread

[![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/Joppy26/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/Joppy26/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

A tiny, earnest kitchen robot in a slipping chef hat, dusted head to toe in
flour, proudly presents its sourdough loaf on a tray. The left side of the
loaf rose into a tall golden dome with pale score marks. The right side did
not get the memo: it sags, folds, and flops over the edge of the tray like
it is melting. The robot has not noticed. The robot is thrilled.

Warm kitchen, pendant lamps, a shelf of jars, a rolling pin, flour on the
counter, flour on the robot, flour everywhere. One clear comic idea, readable
at thumbnail size, no text anywhere in the picture.

## Run

```sh
OUTPUT_DIR=. python3 -P -s main.py
```

This writes `entry.png` (1024x1024) into `OUTPUT_DIR`, or into `/output`
when `OUTPUT_DIR` is not set. The directory is created if needed.

## How it works

`main.py` is pure Python standard library, with no network access and no
file reads. The picture is drawn procedurally into an RGB pixel buffer using
signed-distance shapes (ellipses, rounded rectangles, capsules, and smoothed
polygons), each with a one-pixel anti-aliased edge. The loaf silhouette is a
Catmull-Rom smoothed polygon whose right side deliberately droops below the
tray, shaded with a vertical golden gradient and a warm highlight on the
proud dome. Flour dusting is clusters of soft white puffs plus seeded random
specks, so the output is fully deterministic: the same run always produces
the same bytes. The PNG is encoded by hand with `zlib` and `struct`.
