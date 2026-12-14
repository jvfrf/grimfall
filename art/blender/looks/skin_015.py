"""
skin_015, the Crimson Ossuary (data/skins.json): deep blood-red robes trimmed with dark old bone, and a blood-red
glow in his eyes.
  light:  dark red rags
  medium: a crimson hood with dark bone ribs
  heavy:  dark red-black bone ribcage armour with skull pauldrons and a crimson-glowing crown
  weapon: a dark bone wand and a skull glowing blood-red
"""
import kit as K
import _grave

BLOOD = '#5e0f14'
DARK = '#2a1214'
OLDBONE = '#b5a088'
RED = '#ff3030'


def apply(fig):
    M = {
        'robe': K.material('Blood-red robe', BLOOD, rough=0.8, grit=0.4, bump=0.3, scale=70),
        'hood': K.material('Crimson hood', '#6a1218', rough=0.8, grit=0.4, bump=0.3, scale=70),
        'rags': K.patches(K.material('Dark red rags', '#4a0d10', rough=0.95, grit=0.55, bump=0.6, scale=60), DARK, scale=7, amount=0.35),
        'bone': K.material('Dark old bone', '#7d6c58', rough=0.55, grit=0.45, bump=0.35, scale=40),
        'dark_bone': K.patches(K.material('Red-black bone', '#3a1a1a', rough=0.45, grit=0.45, bump=0.3, scale=40), '#6a2020', scale=9, amount=0.35),
        'glow': K.material('Blood-red glow', '#ff6060', rough=0.3, emit=K.rgb(RED), emit_strength=6.0),
        'leather': K.material('Dark leather', DARK, rough=0.7, grit=0.4, bump=0.3),
        'cape': K.material('Red-black cape', '#2e0a0c', rough=0.85, grit=0.4, bump=0.3, scale=70),
        'hair': K.material('Black hair', '#151112', rough=0.6, grit=0.3, bump=0.5, scale=150),
    }
    _grave.dress(fig, M)
    fig.dress('SkullCap', K.material('Old bone skull', OLDBONE, rough=0.55, grit=0.45, bump=0.35, scale=40))
    fig.dress('SkullJaw', fig.objects['SkullCap'].material_slots[0].material) if fig.has('SkullCap') else None
    if fig.tier == 'heavy':
        fig.dress('SkullPauldron.*', M['dark_bone'])
        glow_crown = K.cracks(K.material('Crimson-glowing crown', '#3a1a1a', rough=0.45, grit=0.4, bump=0.3, scale=30), RED,
                              scale=10, width=0.06, strength=5.0)
        fig.dress('BoneCrown', glow_crown)
        fig.dress('CrownHorn*', glow_crown)
