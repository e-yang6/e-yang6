# Rosie

My profile picture's rose, in 3D, in a little pot with a face. On my profile she bops to a beat, nodding her bloom, cycling through *in the zone*, *pushing commits* and *vibing*, with a new face for each.

## Changing her

```sh
cd rose/src
# with Blender installed (it renders on the GPU if there is one); or `pip install bpy pillow numpy` and use python
blender -b --python model.py -- blooming --out frames          # her body, every frame
blender -b --python model.py -- blooming --face locked         # and each of her faces in PHRASES
pip install pillow numpy
python card.py --frames frames --moods blooming                # pack them into ../cards
```

- `sway.py`: how she moves, and how her stem bends, her petals open and her leaves swing with it. Run it alone to see how far they go and that each loop closes.
- `model.py`: the pot, the rose, the faces and the lights.
- `card.py`: the words, colors and speech bubbles. `PHRASES` is what she cycles through, and the face for each.

The renderer also has four other moods (dormant, thirsty, budding, full-bloom), from when the card followed my commits.

## Credits

The card's pipeline and the idea of turning a profile picture into a 3D mascot come from [Lord Boba](https://github.com/lordboba/lordboba) by Tyler Xiao. The font is [Figtree](https://github.com/erikdkennedy/figtree) (SIL OFL, see `src/Figtree-OFL.txt`).
