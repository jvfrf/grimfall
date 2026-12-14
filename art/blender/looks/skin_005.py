"""
skin_005, the Nightshroud Shadowblade (data/skins.json): matte black with a deep violet sash and violet-lined hood,
faint violet smoke curling at her feet.
  light:  black wraps with a violet sash
  medium: black leather lined with violet and a black mask
  heavy:  black-iron plate with violet trim and a horned mask
  weapon: smoked dark-steel katars
"""
import kit as K
import _shadow

BLACK = '#0f0f12'
VIOLET = '#3c1a5a'
STEEL = '#5a5a66'
GLOW = '#a070d0'


def apply(fig):
    violet = K.material('Deep violet', VIOLET, rough=0.8, grit=0.35, bump=0.3, scale=70)
    M = {
        'cloth': K.material('Matte black cloth', BLACK, rough=1.0, grit=0.3, bump=0.3, scale=70),
        'lining': violet,
        'wraps': K.material('Black wraps', '#141418', rough=1.0, grit=0.4, bump=0.5, scale=80),
        'leather': K.material('Matte black leather', '#121216', rough=0.85, grit=0.35, bump=0.3),
        'iron': K.material('Matte black iron', '#16161a', rough=0.7, metal=0.6, grit=0.35, bump=0.2, scale=30),
        'plate': K.material('Black iron plate', '#18181d', rough=0.55, metal=0.7, grit=0.35, bump=0.2, scale=30),
        'blade': K.patches(K.material('Smoked steel', '#3c3c44', rough=0.4, metal=0.85, grit=0.4, bump=0.2, scale=30), '#1c1c22', scale=12, amount=0.4),
        'guard': K.material('Dark steel', '#24242a', rough=0.5, metal=0.8, grit=0.4, bump=0.2, scale=30),
        'strap': violet,                                   # the sash: belt and straps in deep violet
        'trim': K.material('Violet trim', '#5a2a80', rough=0.5, metal=0.4, grit=0.3, bump=0.15, scale=30),
        'mask': K.material('Black mask', '#101014', rough=0.6, metal=0.3, grit=0.3, bump=0.2, scale=30),
        'eyes': K.material('Violet eyes', GLOW, rough=0.3, emit=K.rgb(GLOW), emit_strength=5.0),
    }
    _shadow.dress(fig, M)
    if fig.tier == 'heavy':
        fig.dress('Spike*', M['trim'])
        fig.dress('Pauldron*', M['plate'])
    # the sash's tail, hanging from the left hip
    fig.add('SashTail', K.G.box((0.05, 0.012, 0.26), taper=(0.7, 1.0)), violet, 'Hips', (0.13, -0.15, 0.9), rot=(0, 8, 0))
    # faint violet smoke curling at her feet
    smoke = K.material('Violet smoke', '#2a1840', rough=1.0, emit=K.rgb(GLOW), emit_strength=0.8)
    for side, knee in ((1, 'Knee.L'), (-1, 'Knee.R')):
        p = fig.rest_of(knee)
        for i, (dx, dy, r) in enumerate(((0.05, -0.04, 0.05), (-0.04, 0.05, 0.04), (0.0, -0.1, 0.035))):
            fig.add(f'Smoke.{side}.{i}', K.G.sphere(r, scale=(1.4, 1.4, 0.45), segs=10, rings=6), smoke, knee,
                    (p.x + dx * side, p.y + dy, 0.05 + 0.02 * i))
