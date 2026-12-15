"""
skin_010, the Obsidian Inquisitor (data/skins.json): black-lacquered armour with silver trim and a deep purple tabard
bearing a silver eye.
  light:  a purple tabard with a silver eye over black clothes
  medium: blackened mail and a black helm under the purple tabard
  heavy:  black-lacquered plate with silver trim, a spiked crest and a purple cape
  weapon: an iron mace and a black shield bearing the silver eye
"""
import kit as K
import _templar

BLACK = '#141418'
PURPLE = '#4a1e5a'
SILVER = '#a8acb4'
SHADOW = '#2a2a30'


def apply(fig):
    silver = K.material('Silver trim', '#c2c6ce', rough=0.3, metal=0.9, grit=0.3, bump=0.15, scale=30)
    lacquer = K.material('Black lacquer', BLACK, rough=0.2, metal=0.4, grit=0.3, bump=0.1, scale=30)
    M = {
        'cloth': K.material('Black cloth', '#1a1a1e', rough=0.85, grit=0.35, bump=0.3, scale=70),
        'tabard': K.material('Purple tabard', PURPLE, rough=0.8, grit=0.3, bump=0.25, scale=70),
        'shield': K.material('Black shield', BLACK, rough=0.25, metal=0.3, grit=0.3, bump=0.1, scale=40),
        'plate': lacquer,
        'mail': K.material('Blackened mail', '#222226', rough=0.5, metal=0.8, grit=0.6, bump=1.0, scale=260),
        'iron': K.material('Dark iron', SHADOW, rough=0.45, metal=0.8, grit=0.4, bump=0.25, scale=30),
        'gold': silver, 'shield_rim': silver, 'crest': lacquer,
        'mace_head': K.material('Iron', '#5a5c62', rough=0.45, metal=0.85, grit=0.4, bump=0.25, scale=30),
        'leather': K.material('Black leather', '#17171a', rough=0.6, grit=0.4, bump=0.3),
        'wood': K.material('Black wood', '#1c1a1a', rough=0.7, grit=0.4, bump=0.3, scale=40),
        'cape': K.material('Purple cape', '#3e1a4c', rough=0.8, grit=0.3, bump=0.25, scale=70),
        'glow': K.material('Violet light', '#d8b0ff', rough=0.2, emit=K.rgb('#a060e0'), emit_strength=6.0),
    }
    _templar.dress(fig, M, 'eye', PURPLE, SILVER, second=BLACK)
    if fig.tier == 'medium':
        fig.dress('Helm*', lacquer)
        fig.dress('NoseGuard', silver)
    if fig.tier == 'heavy' and fig.has('Crest'):
        lo, hi = fig.rest_box('Crest')
        for i in range(5):                                  # a spiked crest: spikes along the ridge
            y = lo.y + (hi.y - lo.y) * (0.1 + 0.2 * i)
            fig.add(f'CrestSpike.{i}', K.G.cone(0.012, 0.0, 0.07 - 0.008 * abs(i - 2), segs=6), silver, 'Neck',
                    ((lo.x + hi.x) / 2, y, hi.z + 0.025), rot=(-15 + 7.5 * i, 0, 0), smooth=False, piece='helm')
