"""
skin_017, the Ashen Ghost (data/skins.json): pale ash-grey wraps and a white porcelain mask, frayed grey cloth
trailing behind her like smoke.
  light:  pale grey wraps and hood
  medium: grey leather with a white porcelain mask
  heavy:  pale steel plate with a white horned mask and trailing grey cloth
  weapon: pale silver katars
"""
import kit as K
import _shadow

ASH = '#b8b6b0'
WHITE = '#e8e6e0'
GREY = '#7a7a7e'
SILVER = '#d0d4da'


def apply(fig):
    porcelain = K.material('White porcelain', '#f2f0ea', rough=0.15, grit=0.15, bump=0.05, scale=30)
    trailing = K.tip(K.material('Frayed grey cloth', '#8e8c88', rough=0.95, grit=0.5, bump=0.6, scale=70), '#5a5a5e', start=0.75, invert=True)
    M = {
        'cloth': K.material('Pale ash cloth', ASH, rough=0.9, grit=0.35, bump=0.3, scale=70),
        'lining': K.material('Grey lining', GREY, rough=0.9, grit=0.35, bump=0.3, scale=70),
        'wraps': K.material('Pale wraps', '#c4c2bc', rough=0.95, grit=0.4, bump=0.5, scale=80),
        'leather': K.material('Grey leather', '#8a8986', rough=0.7, grit=0.4, bump=0.3),
        'iron': K.material('Pale iron', '#9a9ca2', rough=0.45, metal=0.75, grit=0.35, bump=0.2, scale=30),
        'plate': K.material('Pale steel', '#c2c6cc', rough=0.35, metal=0.8, grit=0.35, bump=0.15, scale=30),
        'blade': K.material('Pale silver', SILVER, rough=0.2, metal=0.95, grit=0.25, bump=0.1, scale=30),
        'guard': K.material('Silver guard', '#b4b8c0', rough=0.3, metal=0.9, grit=0.3, bump=0.15, scale=30),
        'strap': K.material('Grey strap', '#6a6a6e', rough=0.7, grit=0.4, bump=0.3),
        'trim': K.material('Silver trim', SILVER, rough=0.25, metal=0.9, grit=0.3, bump=0.15, scale=30),
        'mask': porcelain,
        'eyes': K.material('Hollow eyes', '#101012', rough=0.9),
    }
    _shadow.dress(fig, M)
    fig.dress('Cape', trailing)
    if fig.tier == 'light':
        fig.dress('Mask', M['cloth'])                        # the light tier's mask is a cloth wrap, not porcelain
    if fig.tier != 'heavy' and not fig.has('Cape'):          # frayed cloth trailing behind her
        fig.dress(fig.borrow(fig.name.replace(f'_{fig.tier}', '_heavy'), ['Cape']), trailing)
