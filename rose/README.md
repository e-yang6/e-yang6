# Rosie

My profile picture's rose, in 3D, in a little pot with a face. The card on my profile shows one of five moods, picked every six hours from my contribution graph:

| Mood | When | What she does |
| --- | --- | --- |
| napping | nothing for four days or more | wilts over the side of her pot and snoozes |
| daydreaming | nothing for two or three days | floats in a slow figure of eight |
| curious | a light day | leans one way for a look, then the other |
| focused | a normal day, at least my median for the year | bops along, cycling through *locked in*, *coding* and *making music* |
| thrilled | a day in my top 10% | crouches, spins in the air, and lands in full bloom |

`mood.py` picks the mood and copies that card from `cards/` to `now-light.svg` and `now-dark.svg`. The workflow commits only when the mood changes.

## Changing her

```sh
cd rose/src
# with Blender installed (it renders on the GPU if there is one); or `pip install bpy pillow numpy` and use python
blender -b --python model.py -- thrilled --out frames      # render a mood; do this for all five
blender -b --python model.py -- focused --face locked      # and each of her focused faces in PHRASES
pip install pillow numpy
python card.py --frames frames                             # pack them into ../cards
python ../mood.py --mood thrilled                          # show one
```

- `sway.py`: how she moves, and how her stem bends, her petals open and her leaves swing with it. Run it alone to see how far they go and that each loop closes.
- `model.py`: the pot, the rose, the faces and the lights.
- `card.py`: the words, colors and speech bubbles. `PHRASES` is what she cycles through while focused, and the face for each. All five moods' frames are needed to change these.

## Credits

The card, its pipeline and the idea of a mascot that turns a profile picture into 3D come from [Lord Boba](https://github.com/lordboba/lordboba) by Tyler Xiao. The moods and the way they are read from the graph come from [Mochi](https://github.com/sohamd22/mochi-github) by Soham Daga (MIT, see `MOCHI-LICENSE`). The font is [Figtree](https://github.com/erikdkennedy/figtree) (SIL OFL, see `src/Figtree-OFL.txt`).
