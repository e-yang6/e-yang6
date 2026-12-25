# Rosie

My profile picture's rose, in 3D, in a little pot with a face. The card on my profile shows one of five moods, picked every six hours from my contribution graph:

| Mood | When | What she does |
| --- | --- | --- |
| dormant | nothing for four days or more | wilted over the side of her pot; once a loop a sleepy sigh half-lifts her, and she flops back |
| thirsty | nothing for two or three days | sags lower and lower, sweating, then perks up with a shiver: *water me...* |
| budding | a light day | her bud opens and closes, with a little pop and a wave at the top: *something's growing* |
| blooming | a normal day, at least my median for the year | bops to a beat, nodding, cycling through *in the zone*, *pushing commits* and *making beats* |
| full-bloom | a day in my top 10% | a drum fill of three hops, each bigger, opening wider each time, then a ta-da: *best day ever!!* |

`mood.py` picks the mood and copies that card from `cards/` to `now-light.svg` and `now-dark.svg`. The workflow commits only when the mood changes.

## Changing her

```sh
cd rose/src
# with Blender installed (it renders on the GPU if there is one); or `pip install bpy pillow numpy` and use python
blender -b --python model.py -- full-bloom --out frames    # render a mood; do this for all five
blender -b --python model.py -- blooming --face locked     # and each of her blooming faces in PHRASES
pip install pillow numpy
python card.py --frames frames                             # pack them into ../cards
python ../mood.py --mood full-bloom                        # show one
```

- `sway.py`: how she moves in each mood, and how her stem bends, her petals open and her leaves swing with it. Run it alone to see how far they go and that each loop closes.
- `model.py`: the pot, the rose, the faces and the lights.
- `card.py`: the words, colors and speech bubbles. `PHRASES` is what she cycles through while blooming, and the face for each. All five moods' frames are needed to change these.

## Credits

The card, its pipeline and the idea of a mascot that turns a profile picture into 3D come from [Lord Boba](https://github.com/lordboba/lordboba) by Tyler Xiao. The thresholds for reading the graph come from [Mochi](https://github.com/sohamd22/mochi-github) by Soham Daga (MIT, see `MOCHI-LICENSE`). The font is [Figtree](https://github.com/erikdkennedy/figtree) (SIL OFL, see `src/Figtree-OFL.txt`).
