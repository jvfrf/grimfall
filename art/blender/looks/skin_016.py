"""
skin_016, the Pyre Crusader (data/skins.json): burnished bronze armour etched with flames and a burnt-orange tabard
bearing a black flame.
  light:  a burnt-orange tabard with a black flame
  medium: bronze mail and a bronze helm under the tabard
  heavy:  bronze plate etched with flames, a flame-shaped crest and a scorched cape
  weapon: a mace whose head glows like a forge, and a bronze shield bearing the black flame
"""
import kit as K
import _templar

BRONZE = '#8a5a24'
ORANGE = '#b8501a'
BLACK = '#1a1410'
FORGE = '#ffa040'


def apply(fig):
    bronze = K.material('Burnished bronze', '#a06a2c', rough=0.3, metal=0.9, grit=0.35, bump=0.2, scale=30)
    etched = K.stripes(K.material('Flame-etched bronze', '#9a6428', rough=0.3, metal=0.9, grit=0.35, bump=0.2, scale=30),
                       '#5a3410', scale=14, width=0.8, axis='Z', twist=30)                 # etched flame licks
    M = {
        'cloth': K.material('Brown linen', '#4a3626', rough=0.85, grit=0.35, bump=0.3, scale=70),
        'tabard': K.material('Burnt-orange tabard', ORANGE, rough=0.8, grit=0.35, bump=0.3, scale=70),
        'shield': bronze,
        'plate': etched,
        'mail': K.material('Bronze mail', BRONZE, rough=0.4, metal=0.85, grit=0.6, bump=1.0, scale=260),
        'iron': bronze, 'gold': bronze, 'shield_rim': bronze,
        'mace_head': K.cracks(K.material('Forge-hot iron', '#3a2418', rough=0.5, metal=0.6, grit=0.45, bump=0.25, scale=30),
                              FORGE, scale=12, width=0.08, strength=6.0),
        'crest': K.tip(K.material('Flame crest', ORANGE, rough=0.5, grit=0.35, bump=0.2, scale=40), FORGE, start=0.4, glow=3.0),
        'leather': K.material('Dark leather', '#2c1e14', rough=0.6, grit=0.4, bump=0.3),
        'wood': K.material('Scorched wood', '#2a1e16', rough=0.8, grit=0.45, bump=0.35, scale=40),
        'cape': K.tip(K.material('Scorched cape', '#5a2a12', rough=0.9, grit=0.5, bump=0.4, scale=70), BLACK, start=0.7, invert=True),
        'glow': K.material('Forge light', FORGE, rough=0.2, emit=K.rgb(FORGE), emit_strength=6.0),
    }
    _templar.dress(fig, M, 'flame', ORANGE, BLACK, second='#7a2a0a')
    if fig.tier == 'medium':
        fig.dress('Helm*', bronze)
        fig.dress('NoseGuard', bronze)
