"""
skin_001, the Wildwood Huntress (data/skins.json): a forest ranger in moss-green and bark-brown leathers, armour
plates like bark, an antler circlet and feathers in her braid.
  light:  moss-green leathers and a leaf-patterned cloak, brown hair
  medium: a green hooded leather with bark plates and small antlers on the hood
  heavy:  dark wood-and-bark scale armour with an antlered winged helm
  weapon: the longbow wrapped in green vines with leaf fletching on the arrows
"""
import kit as K

MOSS = '#3f5a2a'
BARK = '#5c4126'
LEAF = '#8f9a5a'
STRAW = '#c8b27a'


def apply(fig):
    M = {}
    M['moss'] = K.material('Moss leather', MOSS, rough=0.75, grit=0.45, bump=0.35)
    M['leafcloth'] = K.patches(K.material('Leaf-patterned cloth', '#33491f', rough=0.9, grit=0.45, bump=0.35, scale=80),
                               LEAF, scale=22, amount=0.33)
    M['bark'] = K.stripes(K.material('Bark plate', BARK, rough=0.9, grit=0.6, bump=1.0, scale=55), '#3a2917', scale=30, width=0.6, twist=0)
    M['bark_dark'] = K.stripes(K.material('Dark bark', '#3b2a18', rough=0.9, grit=0.6, bump=1.0, scale=55), '#24190d', scale=30, width=0.6, twist=0)
    M['scales'] = K.material('Bark scales', '#4a3520', rough=0.85, grit=0.55, bump=0.8, scale=200)
    M['strap'] = K.material('Brown strap', '#4a3220', rough=0.75, grit=0.4, bump=0.3)
    M['hair'] = K.material('Brown hair', '#5a3a20', rough=0.75, grit=0.4, bump=0.5, scale=150)
    M['antler'] = K.tip(K.material('Antler', '#cdbb94', rough=0.6, grit=0.4, bump=0.3, scale=60), '#efe4c8', start=0.7)
    M['wood'] = K.material('Yew', '#6a4a2a', rough=0.7, grit=0.45, bump=0.35, scale=40)
    M['vine'] = K.stripes(K.material('Vine-wrapped yew', '#6a4a2a', rough=0.75, grit=0.45, bump=0.35, scale=40), '#3e6a22',
                          scale=26, width=0.55, twist=40)
    M['leaf'] = K.material('Leaf', '#5f7f30', rough=0.7, grit=0.4, bump=0.3, scale=40)
    M['feather'] = K.tip(K.material('Feather', STRAW, rough=0.8, grit=0.35, bump=0.3, scale=90), '#4a3220', start=0.6)
    M['bronze'] = K.material('Old bronze', '#7a6235', rough=0.5, metal=0.7, grit=0.4, bump=0.25, scale=30)
    M['string'] = K.material('Gut string', '#c9b98e', rough=0.7)

    # the bow wrapped in vines, leaf fletching; the other weapons in yew, bronze and brown leather
    fig.dress_held(M['wood'], M['bronze'], M['strap'], accent=M['bronze'], string=M['string'])
    fig.dress('BowStave', M['vine'])
    fig.dress('Fletch*', M['leaf'])

    fig.swap('Red hair', M['hair'])
    fig.swap('Hair', M['hair'])
    # feathers in her braid, and an antler circlet (light tier, in the head piece: under a helm the helm's own
    # antlers show instead)
    if fig.has('Braid'):
        lo, hi = fig.rest_box('Braid')
        for i, dx in enumerate((-0.025, 0.02)):
            fig.add(f'BraidFeather.{i}', K.G.slab([(0, 0, 0), (0, 0.014, -0.035), (0, 0, -0.1), (0, -0.014, -0.035)], 0.004),
                    M['feather'], 'Neck', ((lo.x + hi.x) / 2 + dx, hi.y - 0.01, hi.z - 0.08 - 0.03 * i), rot=(0, 25 - 50 * i, 0))
    if fig.tier == 'light':
        for side in (1, -1):
            fig.antler(f'Antler.{side}', M['antler'], 'Neck', (0.075 * side, -0.02, 1.84), side, size=0.8)
        fig.add('AntlerBand', K.G.torus(0.098, 0.007, scale=(1.0, 1.12, 1.0)), M['strap'], 'Neck', (0.0, 0.005, 1.8))

    if fig.tier == 'light':
        fig.dress('Chest', M['moss'])
        fig.dress('Skirt', M['moss'])
        fig.dress('Mantle', M['leafcloth'])
        if not fig.has('Cloak'):
            fig.dress(fig.borrow(fig.name.replace('_light', '_medium'), ['Cloak']), M['leafcloth'])
        fig.dress('Bracer*', M['bark'])
        fig.dress('Boot*', M['bark'])
    elif fig.tier == 'medium':
        fig.swap('Forest cloth', M['moss'])
        fig.dress('Cloak', M['leafcloth'])
        fig.dress('Chest', M['moss'])
        fig.dress('Greave*', M['bark'])
        fig.dress('Knee*', M['bark'])
        fig.dress('Bracer*', M['bark'])
        fig.dress('Boot*', M['bark'])
        fig.swap('Brass', M['bronze'])
        if fig.has('Hood'):
            lo, hi = fig.rest_box('Hood')
            for side in (1, -1):
                fig.antler(f'Antler.{side}', M['antler'], 'Neck', (0.07 * side, (lo.y + hi.y) / 2 - 0.02, hi.z - 0.06), side, size=0.75)
    elif fig.tier == 'heavy':
        fig.swap('Chain mail', M['scales'])
        fig.dress('Scales*', M['bark_dark'])
        fig.swap('Steel plate', M['bark_dark'])
        fig.dress('Wing*', M['leaf'])
        fig.dress('Helm*', M['bark'])
        fig.swap('Forest cloth', M['leafcloth'])
        fig.swap('Brass', M['bronze'])
        if fig.has('Helm'):
            lo, hi = fig.rest_box('Helm')
            for side in (1, -1):
                fig.antler(f'Antler.{side}', M['antler'], 'Neck', (0.06 * side, (lo.y + hi.y) / 2 - 0.03, hi.z - 0.03), side, size=0.9,
                           piece='helm')

    fig.swap('Leather', M['moss'])
    fig.swap('Fur', M['leafcloth'])
    fig.swap('Strap', M['strap'])
    fig.swap('Iron', M['bronze'])
    fig.swap('Crimson coat', M['leaf'])
