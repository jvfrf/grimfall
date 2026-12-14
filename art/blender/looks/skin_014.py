"""
skin_014, the Cinder Prophet (data/skins.json): tattered ash-grey robes dusted with soot, her eyes burning orange.
  light:  ash-grey rags
  medium: tattered grey robes with a hood
  heavy:  grey robes with charred bone pauldrons and a crown of blackened spikes
  weapon: the staff crowned with a charred skull, the orb a ball of black smoke and embers
"""
import math
import kit as K

ASH = '#6b6660'
SOOT = '#2a2724'
FIRE = '#ff7a1a'
SCORCH = '#3c1a0c'


def apply(fig):
    M = {}
    M['robe'] = K.patches(K.material('Ash-grey robe', ASH, rough=0.95, grit=0.55, bump=0.5, scale=60), SOOT, scale=7, amount=0.35)
    M['rags'] = K.tip(K.patches(K.material('Ash rags', '#5d5852', rough=0.95, grit=0.6, bump=0.7, scale=60), SOOT, scale=7, amount=0.4),
                      SCORCH, start=0.85, invert=True)                              # scorched at the hems
    M['bone'] = K.patches(K.material('Charred bone', '#8a7e6a', rough=0.7, grit=0.5, bump=0.4, scale=40), '#1c1714', scale=9, amount=0.45)
    M['spike'] = K.tip(K.material('Blackened iron', '#1d1a18', rough=0.6, metal=0.6, grit=0.5, bump=0.3, scale=30), SCORCH, start=0.7)
    M['eyes'] = K.material('Burning eyes', FIRE, rough=0.3, emit=K.rgb(FIRE), emit_strength=7.0)
    M['smoke'] = K.cracks(K.material('Black smoke', '#121010', rough=1.0, grit=0.6, bump=0.8, scale=30), FIRE, scale=8, width=0.05, strength=6.0)
    M['leather'] = K.material('Sooty leather', '#2b2622', rough=0.75, grit=0.5, bump=0.35)
    M['wood'] = K.material('Burnt wood', '#2a221d', rough=0.9, grit=0.55, bump=0.5, scale=40)
    M['hair'] = K.material('Ash hair', '#4b4744', rough=0.8, grit=0.4, bump=0.5, scale=150)

    fig.dress_held(M['wood'], M['spike'], M['leather'], accent=M['spike'], glow=M['eyes'])
    fig.swap('Eye', M['eyes'])
    fig.swap('Hair', M['hair'])

    # the orb a ball of black smoke and embers; the staff crowned with a charred skull (the crystal burns in its eyes)
    fig.dress('OrbCore', M['smoke'])
    if fig.has('StaffCrystal'):
        lo, hi = fig.rest_box('StaffCrystal')
        c = (lo + hi) / 2
        fig.add('StaffSkull', K.G.sphere(0.052, scale=(0.9, 1.0, 1.0)), M['bone'], 'Staff', (c.x, c.y, c.z + 0.01))
        fig.add('StaffJaw', K.G.box((0.06, 0.05, 0.03), taper=(1.1, 1.0)), M['bone'], 'Staff', (c.x, c.y - 0.02, c.z - 0.045))
        for side in (1, -1):
            fig.add(f'StaffSkullEye.{side}', K.G.sphere(0.011), M['eyes'], 'Staff', (c.x + 0.018 * side, c.y - 0.046, c.z + 0.012))
        K.bpy.data.objects.remove(fig.objects['StaffCrystal'], do_unlink=True)

    fig.dress('Robe', M['rags'] if fig.tier == 'light' else M['robe'])
    fig.dress('Chest', M['rags'] if fig.tier == 'light' else M['robe'])
    fig.dress('Bell*', M['rags'])
    if fig.tier == 'medium':
        fig.dress('Mantle', M['rags'])
        fig.dress('Corset', M['leather'])
        if not fig.has('Hood'):
            fig.dress(fig.borrow('huntress_medium', ['Hood', 'HoodPeak', 'HoodRim']), M['robe'])
        for n in ('Circlet', 'CircletGem'):          # the hood replaces the circlet
            if fig.has(n):
                K.bpy.data.objects.remove(fig.objects[n], do_unlink=True)
    elif fig.tier == 'heavy':
        fig.dress('Pauldron.*', M['bone'])
        fig.dress('PauldronTrim*', M['bone'])
        fig.dress('Collar', M['rags'])
        fig.dress('Cape', M['rags'])
        fig.dress('Crown', M['spike'])
        fig.dress('CrownGem', M['eyes'])
        if fig.has('Crown'):
            lo, hi = fig.rest_box('Crown')
            c = (lo + hi) / 2
            rx, ry = (hi.x - lo.x) / 2, (hi.y - lo.y) / 2
            for i in range(9):
                a = 2 * math.pi * i / 9
                h = 0.09 if i % 2 == 0 else 0.06
                lean = 12
                fig.add(f'CrownSpike.{i}', K.G.cone(0.014, 0.0, h, segs=6), M['spike'], 'Neck',
                        (c.x + rx * math.sin(a), c.y - ry * math.cos(a), hi.z + h / 2 - 0.01),
                        rot=(lean * math.cos(a), lean * math.sin(a), 0), smooth=False)
    fig.dress('RobeHem', M['rags'])

    fig.swap('Old gold', M['spike'])
    fig.swap('Crimson coat', M['rags'])
    fig.swap('Leather', M['leather'])
    fig.swap('Strap', M['leather'])
    fig.swap('Black iron', M['spike'])
