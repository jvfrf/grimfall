"""
skin_003, the Bone-white Gravecaller (data/skins.json): everything bleached. Ivory bone armour, white-grey robes,
chalk-pale skin, and a cold pale-blue glow instead of green in his eyes, wand and skull.
  light:  bleached grey-white rags
  medium: a white hood with ivory bone ribs
  heavy:  polished ivory ribcage armour, skull pauldrons and an ivory horned crown
  weapon: an ivory wand and a bleached skull, both glowing pale blue
"""
import kit as K
import _grave

IVORY = '#e6dfcf'
GREYWHITE = '#b8b2a6'
SHADE = '#8a8478'
COLD = '#a8d8ff'


def apply(fig):
    M = {
        'robe': K.material('White-grey robe', '#9c978d', rough=0.85, grit=0.35, bump=0.3, scale=70),
        'hood': K.material('White hood', '#d4cfc4', rough=0.85, grit=0.3, bump=0.3, scale=70),
        'rags': K.patches(K.material('Bleached rags', '#a9a397', rough=0.95, grit=0.5, bump=0.6, scale=60), SHADE, scale=8, amount=0.3),
        'bone': K.material('Ivory', IVORY, rough=0.35, grit=0.3, bump=0.2, scale=40),
        'dark_bone': K.material('Polished ivory', '#d8cfb8', rough=0.25, grit=0.3, bump=0.15, scale=40),
        'glow': K.material('Cold pale fire', '#eaf6ff', rough=0.2, emit=K.rgb(COLD), emit_strength=7.0),
        'leather': K.material('Pale leather', '#6e685d', rough=0.7, grit=0.4, bump=0.3),
        'cape': K.material('Grey-white cape', '#a39d91', rough=0.85, grit=0.35, bump=0.3, scale=70),
        'hair': K.material('White hair', '#ecebe6', rough=0.6, grit=0.25, bump=0.4, scale=150),
        'skin': K.material('Chalk skin', '#e4e0d8', rough=0.6, grit=0.2, bump=0.2, scale=50, sss=0.05),
    }
    _grave.dress(fig, M)
