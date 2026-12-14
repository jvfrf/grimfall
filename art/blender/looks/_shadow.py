"""Shared shape of the three Shadowblade skins."""
import kit as K


def dress(fig, M):
    """M: cloth (shadow cloth), lining (hood rim), wraps (rags), leather, iron (black iron), plate (heavy black iron
    pieces), blade, guard, strap, trim (old gold, buckles), mask, eyes."""
    fig.dress('KatarBlade*', M['blade'])
    fig.dress('KatarGuard*', M['guard'])
    fig.dress('Mask', M['mask'])
    fig.dress('MaskHorn*', M['mask'])
    fig.dress('MaskSlit*', M['eyes'])
    fig.dress('HoodRim', M['lining'])
    fig.swap('Shadow cloth', M['cloth'])
    fig.swap('Rags', M['wraps'])
    fig.swap('Leather', M['leather'])
    fig.swap('Black iron', M['plate'] if fig.tier == 'heavy' else M['iron'])
    fig.swap('Strap', M['strap'])
    fig.swap('Iron', M['trim'])
    fig.swap('Old gold', M['trim'])


def fangs(fig, mat, length=0.045):
    """Two fangs hanging from the bottom of the mask."""
    if not fig.has('Mask'):
        return
    lo, hi = fig.rest_box('Mask')
    for side in (1, -1):
        fig.add(f'Fang.{side}', K.G.cone(0.0, 0.011, length, segs=6), mat, 'Neck',
                (0.028 * side, lo.y + 0.012, lo.z + 0.008 - length / 2), rot=(-8, 0, 0), smooth=False)
