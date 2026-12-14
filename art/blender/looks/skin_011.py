"""
skin_011, Venomfang (data/skins.json): dark green and black leathers with bone-yellow trims and a fanged mask.
  light:  dark green wraps with bone-yellow bindings
  medium: green-black leather with a fanged mask
  heavy:  dark green iron plate with bone-yellow edges and a horned fanged mask
  weapon: katars dripping bright green venom
"""
import kit as K
import _shadow

DARK = '#1e2a1a'
GREEN = '#3a5a2a'
BONE = '#d8c87a'
VENOM = '#7aff3a'


def apply(fig):
    bone = K.material('Bone-yellow', BONE, rough=0.55, grit=0.4, bump=0.3, scale=40)
    venom = K.material('Venom', VENOM, rough=0.15, emit=K.rgb(VENOM), emit_strength=4.0)
    M = {
        'cloth': K.material('Dark green cloth', DARK, rough=0.9, grit=0.35, bump=0.3, scale=70),
        'lining': K.material('Green lining', GREEN, rough=0.85, grit=0.35, bump=0.3, scale=70),
        'wraps': K.stripes(K.material('Dark green wraps', '#22301c', rough=0.95, grit=0.45, bump=0.5, scale=80), BONE, scale=22, width=0.85, twist=0),
        'leather': K.material('Green-black leather', '#18201a', rough=0.65, grit=0.4, bump=0.3),
        'iron': K.material('Green-black iron', '#1a221a', rough=0.5, metal=0.7, grit=0.4, bump=0.2, scale=30),
        'plate': K.material('Dark green plate', '#22341e', rough=0.45, metal=0.7, grit=0.4, bump=0.2, scale=30),
        'blade': K.tip(K.material('Venom-wet steel', '#4a5a48', rough=0.3, metal=0.85, grit=0.4, bump=0.2, scale=30),
                       VENOM, start=0.6, invert=True, glow=2.5),
        'guard': K.material('Bone guard', BONE, rough=0.55, grit=0.4, bump=0.3, scale=40),
        'strap': bone, 'trim': bone,
        'mask': K.material('Green-black mask', '#141c14', rough=0.5, metal=0.4, grit=0.35, bump=0.2, scale=30),
        'eyes': venom,
    }
    _shadow.dress(fig, M)
    if fig.tier == 'heavy':
        fig.dress('Spike*', bone)
        fig.dress('Pauldron*', M['plate'])
        fig.dress('MaskHorn*', bone)
    _shadow.fangs(fig, bone)
    # venom drops beading along each katar's blade
    for side in ('L', 'R'):
        name = f'KatarBlade.{side}'
        if fig.has(name):
            lo, hi = fig.rest_box(name)
            for i, t in enumerate((0.55, 0.8)):
                p = lo + (hi - lo) * t
                fig.add(f'Venom.{side}.{i}', K.G.sphere(0.009, scale=(1, 1, 1.5), segs=8, rings=5), venom, f'Katar.{side}',
                        (p.x, p.y, lo.z - 0.006))
