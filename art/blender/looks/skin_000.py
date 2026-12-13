"""
skin_000, the Bloodforged Reaver (data/skins.json): war-painted in dried blood, blackened iron and oxblood-red
lacquer with dull bronze rivets, red handprints of war paint across his chest and face, crimson cords in his
braided beard.
  light:  furs dyed a dark oxblood red over a black leather kilt
  medium: blackened studded leather with oxblood panels and a horned black-iron helm
  heavy:  blackened plate lacquered oxblood red, bronze-rimmed spiked pauldrons, a horned great helm with
          red-tipped horns
  weapon: the blade dark and blood-rusted, the haft wrapped in red cord
"""
import kit as K

BLACK_LEATHER = '#30261f'
BLACK_IRON = '#2e2c2e'
OXBLOOD = '#6a1712'
BLOOD = '#8a140f'      # dried blood war paint
CRIMSON = '#a01818'
BRONZE = '#a47c3e'
HAIR = '#3b1a10'


def apply(fig):
    M = {}
    M['leather'] = K.material('Bloodforged leather', BLACK_LEATHER, rough=0.7, grit=0.45, bump=0.35)
    M['studded'] = K.studs(K.material('Bloodforged studded leather', BLACK_LEATHER, rough=0.7, grit=0.45, bump=0.35), BRONZE, density=28, size=0.24)
    M['oxblood_leather'] = K.material('Oxblood leather', OXBLOOD, rough=0.65, grit=0.4, bump=0.3)
    M['iron'] = K.material('Bloodforged iron', BLACK_IRON, rough=0.5, metal=0.8, grit=0.4, bump=0.25, scale=30)
    M['mail'] = K.material('Blackened mail', '#3a3838', rough=0.6, metal=0.7, grit=0.75, bump=1.0, scale=260)
    M['bronze'] = K.material('Dull bronze', BRONZE, rough=0.45, metal=0.85, grit=0.4, bump=0.2, scale=30)
    M['cloth'] = K.material('Oxblood cloth', OXBLOOD, rough=0.9, grit=0.45, bump=0.3, scale=70)
    M['fur'] = K.material('Oxblood fur', '#4a1612', rough=0.95, grit=0.6, bump=0.9, scale=120)
    M['lacquer'] = K.patches(K.material('Oxblood lacquer', '#5c1512', rough=0.5, metal=0.45, grit=0.35, bump=0.15, scale=20),
                             BLACK_IRON, scale=7, amount=0.3, rough=0.5, metal=0.8)
    M['plate'] = K.material('Blackened plate', '#38363a', rough=0.42, metal=0.8, grit=0.35, bump=0.15, scale=20)
    M['horn'] = K.tip(K.material('Black horn', '#2a2420', rough=0.45, grit=0.35, bump=0.2, scale=40), CRIMSON, start=0.6)
    M['blade'] = K.patches(K.material('Blood-rusted iron', '#3c3a3a', rough=0.55, metal=0.75, grit=0.5, bump=0.3, scale=30),
                           '#4a0f0a', scale=9, amount=0.4, rough=0.75, metal=0.2)
    M['cord'] = K.stripes(K.material('Red cord', '#2a0c0a', rough=0.85, grit=0.4, bump=0.4, scale=90), CRIMSON, scale=40, width=0.45)
    M['beard'] = K.stripes(K.material('Bloodforged beard', HAIR, rough=0.8, grit=0.4, bump=0.5, scale=150), CRIMSON, scale=14, width=0.78, twist=0)

    skin = [s.material for s in fig.objects['Body'].material_slots][0].copy()
    skin.name = 'Bloodforged skin'
    # war paint: a handprint on the chest (palm and fingers), smears across the ribs, a band across the eyes
    K.body_paint(skin, fig.objects['Body'], [
        ((0.07, -0.19, 1.38), (0.06, 0.08, 0.06)),                     # palm, left of the chest
        ((0.04, -0.19, 1.47), (0.018, 0.08, 0.05)), ((0.075, -0.19, 1.48), (0.018, 0.08, 0.05)),
        ((0.11, -0.19, 1.465), (0.018, 0.08, 0.05)), ((0.135, -0.19, 1.42), (0.018, 0.08, 0.04)),
        ((-0.10, -0.17, 1.26), (0.10, 0.08, 0.025)),                   # smear across the right ribs
        ((0.0, -0.12, 1.78), (0.11, 0.08, 0.022)),                     # band across the eyes
        ((0.29, -0.05, 1.33), (0.05, 0.08, 0.10)), ((-0.30, -0.05, 1.31), (0.05, 0.08, 0.10)),  # upper arms
    ], BLOOD)
    fig.dress([fig.objects['Body']], skin)
    if fig.has('Beard'):
        fig.dress('Beard', M['beard'])

    # the weapon first (everything hanging on the weapon's pivot), so the general swaps don't reach it
    weapon = [ob for ob in fig.objects if ob.parent and ob.parent.name == 'Axe' and ob.type == 'MESH']
    for ob in weapon:
        mats = {s.material.name for s in ob.material_slots if s.material}
        if mats & {'Wood'}:
            fig.dress([ob], M['cord'])
        elif mats & {'Leather', 'Strap'}:
            fig.dress([ob], M['cord'])
        elif mats & {'Old gold', 'Brass'}:
            fig.dress([ob], M['bronze'])
        else:
            fig.dress([ob], M['blade'])

    if fig.tier == 'light':
        fig.swap('Fur', M['fur'])
        fig.dress('Kilt', M['leather'])
        fig.swap('Cloth', M['cloth'])
        fig.swap('Strap', M['leather'])
        fig.dress('Horn*', M['horn'])
    elif fig.tier == 'medium':
        # blackened studded leather with oxblood panels: vertical bands around the jerkin
        panels = K.stripes(K.studs(K.material('Bloodforged jerkin', BLACK_LEATHER, rough=0.7, grit=0.45, bump=0.35), BRONZE, density=28, size=0.24),
                           OXBLOOD, scale=2.5, width=0.6, axis='X', twist=0)
        fig.dress('Hauberk', panels)
        fig.dress('MailSkirt', M['leather'])
        fig.dress('Sleeve*', M['leather'])
        fig.dress('Coif', M['mail'])
        fig.swap('Cloth', M['cloth'])
        fig.swap('Fur', M['fur'])
        fig.dress('Pauldron*', M['studded'])
        fig.dress('Belt', M['oxblood_leather'])
        if not fig.has('Horn.1'):  # the horned black-iron helm: the light tier's horns, moved onto the narrower medium helm
            for ob in fig.dress(fig.borrow('reaver_light', ['Horn.1', 'Horn.-1']), M['horn']):
                side = 1 if ob.name.startswith('Horn.1') else -1
                # made at (0.14 * side, -0.02, 1.86) on the light helm; the medium helm is a cone, narrower up there
                ob.location += K.Vector((-0.045 * side, 0.0, -0.035))
                ob.rotation_euler = (0.0, K.math.radians(55 * side), 0.0)
                ob.scale = (1.7, 1.7, 1.6)
    elif fig.tier == 'heavy':
        fig.dress(fig.find('Cuirass', 'Ridge', 'Helm', 'Pauldron.*', 'Fauld.*'), M['lacquer'])
        fig.swap('Steel plate', M['plate'])
        fig.dress('Horn*', M['horn'])
        fig.swap('Royal cloth', M['cloth'])
        fig.swap('Old gold', M['bronze'])
        fig.dress('Spike.[LR]', M['iron'])

    fig.swap('Leather', M['leather'])
    fig.swap('Iron', M['iron'])
    fig.swap('Black iron', M['iron'])
    fig.swap('Rusted iron', M['bronze'])
    fig.swap('Chain mail', M['mail'])
    fig.dress('Buckle', M['bronze'])
    fig.dress('Rivet*', M['bronze'])
