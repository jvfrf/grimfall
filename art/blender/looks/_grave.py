"""Shared shape of the three Gravecaller skins: which parts take which of a skin's materials."""


def dress(fig, M):
    """M: robe, hood, rags, bone, dark_bone (ribcage, wand head), glow, leather, cape, hair (optional)."""
    fig.swap('Soul fire', M['glow'])
    fig.swap('Old bone', M['dark_bone'])
    fig.swap('Bone', M['bone'])
    fig.swap('Rags', M['rags'])
    fig.swap('Violet robe', M['robe'])
    for n in ('Hood', 'HoodPeak', 'HoodRim', 'Cowl'):
        fig.dress(n, M['hood'])
    fig.swap('Shadow cloth', M['cape'])
    fig.swap('Leather', M['leather'])
    fig.swap('Strap', M['leather'])
    if 'hair' in M:
        fig.swap('Hair', M['hair'])
    if 'skin' in M:
        fig.dress([fig.objects['Body']], M['skin'])
