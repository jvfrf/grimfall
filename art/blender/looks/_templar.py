"""Shared shape of the three Templar skins: the heraldry (the emblem that replaces the cross) and which parts
take which of a skin's materials."""
import kit as K

CROSSES = ('TabardCross.h', 'TabardCross.v', 'ShieldCross.h', 'ShieldCross.v', 'ChestCross.h', 'ChestCross.v')


def dress(fig, M, kind, field, mark, second=None):
    """M: cloth (linen undershirt), tabard (the field colour, a material to copy), plate, mail, iron, gold (trim),
    leather, wood, cape, crest, shield_rim, mace_head, glow. kind: the emblem. field: the tabard's base colour."""
    fig.dress_held(M['wood'], M['iron'], M['leather'], accent=M['gold'], blade=M['plate'], glow=M['glow'])
    for name in ('MaceHead', 'Flange*'):
        fig.dress(name, M['mace_head'])
    fig.dress('ShieldBoss', M['shield_rim'])
    fig.dress('ScepHaft', M['plate'])
    # the emblem in place of the cross, on the tabard and the shield
    for n in CROSSES:
        if fig.has(n):
            K.bpy.data.objects.remove(fig.objects[n], do_unlink=True)
    if fig.has('Tabard'):
        m = M['tabard'].copy()
        m.name = M['tabard'].name + ' (tabard)'
        K.emblem(m, fig.objects['Tabard'], kind, mark, center=(0.5, 0.64), radius=0.085, plane='XZ', second=second)
        fig.dress('Tabard', m)
    if fig.has('ShieldFace'):
        m = M['shield'].copy()
        m.name = M['shield'].name + ' (shield)'
        K.emblem(m, fig.objects['ShieldFace'], kind, mark, center=(0.5, 0.58), radius=0.2 if kind == 'flame' else 0.15, plane='YZ', second=second)
        fig.dress('ShieldFace', m)
    fig.dress('Crest', M['crest'])
    fig.dress('Cape', M['cape'])
    fig.swap('Linen', M['cloth'])
    fig.swap('Chain mail', M['mail'])
    fig.swap('Bright plate', M['plate'])
    fig.swap('Iron', M['iron'] if fig.tier != 'medium' else M['plate'])
    fig.swap('Black iron', M['iron'])
    fig.swap('Old gold', M['gold'])
    fig.swap('Leather', M['leather'])
    fig.swap('Royal cloth', M['cape'])
    fig.swap('White tabard', M['tabard'])
