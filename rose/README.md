# The rose

My profile picture, in 3D. The card on my profile shows one of five moods, picked every six hours from my contribution graph:

| Mood | When |
| --- | --- |
| napping | nothing for four days or more |
| daydreaming | nothing for two or three days |
| curious | a light day |
| focused | a normal day, at least my median for the year |
| thrilled | a day in my top 10% |

`mood.py` picks the mood and copies that card from `cards/` to `now-light.svg` and `now-dark.svg`. The workflow commits only when the mood changes.

## Changing it

```sh
cd rose/src
blender -b -P model.py -- --out frames      # model the rose in Blender and render every mood (GPU, ~10 min)
pip install pillow numpy
python card.py --frames frames              # pack the frames into ../cards
python ../mood.py --mood thrilled           # show one
```

- `model.py`: the petals, stem, leaves, lights, and how each mood moves.
- `card.py`: the words, colors, speech bubbles and sparkles.

## Credits

The idea of a character whose mood follows the contribution graph, the five moods and how they're read come from [Mochi](https://github.com/sohamd22/mochi-github) by Soham Daga (MIT). The font is [Figtree](https://github.com/erikdkennedy/figtree) (SIL OFL, see `src/Figtree-OFL.txt`).
