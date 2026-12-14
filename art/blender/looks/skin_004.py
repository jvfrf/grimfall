"""
skin_004, the Gilded Templar (data/skins.json): gleaming gold leaf over white enamel, a gold sunburst in place of the
crimson cross.
  light:  a white tabard with a gold sunburst
  medium: gilded mail and a gilded helm under the sunburst tabard
  heavy:  white-and-gold plate heavy with gold leaf, a sunburst crest and a white cape
  weapon: a gold-flanged mace and a gold-rimmed shield bearing the sunburst
"""
import kit as K
import _templar

WHITE = '#f2ede2'
GOLD = '#c99a2e'
DEEP = '#8a6a20'
SHINE = '#fff2c0'


def apply(fig):
    gold = K.material('Gold leaf', GOLD, rough=0.25, metal=0.95, grit=0.3, bump=0.15, scale=30)
    M = {
        'cloth': K.material('White linen', '#e6e0d2', rough=0.85, grit=0.3, bump=0.3, scale=70),
        'tabard': K.material('White tabard (gilded)', WHITE, rough=0.8, grit=0.25, bump=0.25, scale=70),
        'shield': K.material('White enamel', WHITE, rough=0.35, grit=0.25, bump=0.15, scale=40),
        'plate': K.patches(K.material('White enamel plate', '#e9e4d8', rough=0.3, metal=0.2, grit=0.25, bump=0.15, scale=30),
                           GOLD, scale=6, amount=0.3, rough=0.25, metal=0.95),                   # heavy with gold leaf
        'mail': K.material('Gilded mail', '#b8902e', rough=0.4, metal=0.9, grit=0.6, bump=1.0, scale=260),
        'iron': gold, 'gold': gold, 'shield_rim': gold, 'mace_head': gold, 'crest': gold,
        'leather': K.material('White leather', '#cfc6b2', rough=0.6, grit=0.35, bump=0.3),
        'wood': K.material('Pale wood', '#a8895a', rough=0.7, grit=0.4, bump=0.3, scale=40),
        'cape': K.material('White cape', WHITE, rough=0.8, grit=0.25, bump=0.25, scale=70),
        'glow': K.material('Golden light', SHINE, rough=0.2, emit=K.rgb(SHINE), emit_strength=6.0),
    }
    _templar.dress(fig, M, 'sunburst', WHITE, GOLD)
    if fig.tier == 'medium':
        fig.dress('Helm*', gold)
        fig.dress('NoseGuard', gold)
