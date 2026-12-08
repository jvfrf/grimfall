"""
Phase 4 item content: bases, affixes, uniques, sets, Corrupted items, runes, runewords and relics.

    python3 tools/content/phase4_content.py

Merges by id into the data files (an entry with the same id is replaced, new ones are appended), so it can
be run again after an edit here. The data files stay the source the game reads; this is where the Phase 4
designs were written, with every trigger's tooltip text made from the trigger itself so they read alike.
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA = os.path.join(ROOT, 'data')
sys.path.insert(0, os.path.dirname(__file__))
from content_text import trigger, every, hit, crit, block, dodge, start, below, stacks, applied  # noqa: E402,F401
from content_text import dmg, status, heal, buff, curse, barrier, cleanse, immune  # noqa: E402,F401
from content_text import roll_trigger  # noqa: E402

ALL_RES = lambda v: {'fireResist': v, 'coldResist': v, 'lightningResist': v, 'poisonResist': v}  # noqa: E731

# ======================================================================= bases (29 new; 76 in all)

def base(id, name, slot, look, size, lvl, sockets, stats, classes=None, two=False):
    b = {'id': id, 'name': name, 'slot': slot}
    if look:
        b['look'] = look
    if two:
        b['twoHanded'] = True
    if classes:
        b['classes'] = classes
    b.update({'size': size, 'levelReq': lvl, 'maxSockets': sockets, 'stats': stats})
    return b


BASES = [
    # weapons anyone can use (their looks have Reaver sprites)
    base('kris', 'Kris', 'mainHand', 'dagger', [1, 2], 5, 2, {'minDamage': 4, 'maxDamage': 8, 'attackSpeed': 0.2, 'critChance': 5}),
    base('falchion', 'Falchion', 'mainHand', 'sword', [1, 3], 9, 3, {'minDamage': 11, 'maxDamage': 17}),
    base('double_axe', 'Double Axe', 'mainHand', 'axe', [2, 3], 8, 3, {'minDamage': 10, 'maxDamage': 19, 'attackSpeed': -0.05}),
    base('giant_axe', 'Giant Axe', 'mainHand', 'great_axe', [2, 4], 10, 4, {'minDamage': 16, 'maxDamage': 30, 'attackSpeed': -0.15}, two=True),
    base('great_maul', 'Great Maul', 'mainHand', 'maul', [2, 4], 12, 4, {'minDamage': 22, 'maxDamage': 36, 'attackSpeed': -0.25}, two=True),
    # maces (user's yes, 2026-12-06): blunt, so each ignores part of the target's armour; drawn with the Templar's mace
    base('mace', 'Mace', 'mainHand', 'mace', [1, 3], 2, 2, {'minDamage': 4, 'maxDamage': 8, 'armorPierce': 10}),
    base('morning_star', 'Morning Star', 'mainHand', 'mace', [2, 3], 6, 3, {'minDamage': 8, 'maxDamage': 14, 'attackSpeed': -0.05, 'armorPierce': 12}),
    base('flail', 'Flail', 'mainHand', 'mace', [2, 3], 9, 3, {'minDamage': 6, 'maxDamage': 22, 'attackSpeed': -0.05, 'armorPierce': 15}),
    # class weapons and off-hands
    base('gothic_bow', 'Gothic Bow', 'mainHand', 'bow', [2, 4], 12, 5, {'minDamage': 14, 'maxDamage': 26, 'distance': 3}, ['huntress'], two=True),
    base('pilum', 'Pilum', 'mainHand', 'javelin', [1, 4], 10, 3, {'minDamage': 12, 'maxDamage': 18, 'distance': 1.5}, ['huntress']),
    base('quiver', 'Quiver', 'offHand', 'quiver', [1, 3], 1, 0, {'minDamage': 1, 'maxDamage': 2}, ['huntress']),
    base('barbed_quiver', 'Barbed Quiver', 'offHand', 'quiver', [1, 3], 7, 0, {'minDamage': 2, 'maxDamage': 4, 'bleedChance': 5}, ['huntress']),
    base('archon_staff', 'Archon Staff', 'mainHand', 'staff', [1, 4], 11, 5, {'minDamage': 6, 'maxDamage': 13, 'distance': 2, 'elementalBonus': 45}, ['pyromancer'], two=True),
    base('inferno_rod', 'Inferno Rod', 'mainHand', 'rod', [1, 2], 8, 2, {'minDamage': 4, 'maxDamage': 8, 'distance': 2, 'elementalBonus': 15, 'fireDamage': 2}, ['pyromancer']),
    base('eldritch_orb', 'Eldritch Orb', 'offHand', 'orb', [1, 2], 11, 2, {'elementalBonus': 25, 'maxHp': 20}, ['pyromancer']),
    base('lich_wand', 'Lich Wand', 'mainHand', 'wand', [1, 2], 11, 2, {'minDamage': 6, 'maxDamage': 10, 'distance': 2, 'poisonPower': 30, 'elementalBonus': 15}, ['gravecaller']),
    base('gargoyle_head', 'Gargoyle Head', 'offHand', 'head', [2, 2], 11, 2, {'maxHp': 35, 'elementalBonus': 20, 'armor': 8}, ['gravecaller']),
    base('aegis', 'Aegis', 'offHand', 'kite', [2, 3], 10, 3, {'blockChance': 22, 'armor': 18, 'holyDamage': 4}, ['templar']),
    base('runic_talon', 'Runic Talon', 'mainHand', 'katar', [1, 3], 12, 3, {'minDamage': 11, 'maxDamage': 17, 'attackSpeed': 0.2, 'critChance': 10}, ['shadowblade']),
    # shields and armour
    base('gothic_shield', 'Gothic Shield', 'offHand', 'tower', [2, 3], 11, 3, {'blockChance': 26, 'armor': 28, 'attackSpeed': -0.05}),
    base('skull_cap', 'Skull Cap', 'helm', None, [2, 2], 3, 1, {'armor': 8, 'maxHp': 12}),
    base('death_mask', 'Death Mask', 'helm', None, [2, 2], 8, 2, {'armor': 14, 'maxHp': 18, 'critChance': 2}),
    base('crown', 'Crown', 'helm', None, [2, 2], 11, 2, {'armor': 16, 'maxHp': 30}),
    base('studded_leather', 'Studded Leather', 'armor', 'light', [2, 3], 3, 2, {'armor': 22, 'maxHp': 12, 'dodgeChance': 2}),
    base('breast_plate', 'Breast Plate', 'armor', 'medium', [2, 3], 6, 3, {'armor': 34, 'maxHp': 18}),
    base('gothic_plate', 'Gothic Plate', 'armor', 'heavy', [2, 3], 11, 3, {'armor': 58, 'maxHp': 30, 'attackSpeed': -0.05}),
    base('heavy_gloves', 'Heavy Gloves', 'gloves', None, [2, 2], 3, 0, {'armor': 5}),
    base('war_gauntlets', 'War Gauntlets', 'gloves', None, [2, 2], 10, 0, {'armor': 12}),
    base('mesh_belt', 'Mesh Belt', 'belt', None, [2, 1], 3, 0, {'maxHp': 15, 'armor': 2}),
    base('plated_belt', 'Plated Belt', 'belt', None, [2, 1], 9, 0, {'maxHp': 35, 'armor': 7}),
    base('heavy_boots', 'Heavy Boots', 'boots', None, [2, 2], 3, 0, {'armor': 5}),
    base('war_boots', 'War Boots', 'boots', None, [2, 2], 10, 0, {'armor': 12, 'dodgeChance': 3}),
]

# ======================================================================= affixes (63 new; 90 in all, 30 with triggers)

ANY = ['mainHand', 'offHand', 'helm', 'armor', 'gloves', 'belt', 'boots', 'ring', 'amulet', 'charm']
ARMOUR = ['armor', 'helm', 'offHand', 'gloves', 'belt', 'boots']
JEWEL = ['ring', 'amulet']


def affix(id, name, kind, lvl, slots, stats=None, tags=(), trig=None, looks=None):
    a = {'id': id, 'name': name, 'kind': kind, 'levelReq': lvl, 'slots': slots, 'tags': list(tags)}
    if stats:
        a['stats'] = stats
    if trig:
        a['trigger'] = trig
    if looks:
        a['looks'] = looks
    return a


P, S = 'prefix', 'suffix'
AFFIXES = [
    # ---- prefixes: higher tiers of the old ones
    affix('deadly', 'Deadly', P, 6, ['mainHand', 'charm'], {'minDamage': [2, 5], 'maxDamage': [4, 9]}),
    affix('vicious', 'Vicious', P, 10, ['mainHand'], {'minDamage': [4, 8], 'maxDamage': [7, 14]}),
    affix('savage', 'Savage', P, 1, ['mainHand'], {'damageBonus': [5, 12]}),
    affix('merciless', 'Merciless', P, 10, ['mainHand'], {'damageBonus': [25, 40]}),
    affix('ironclad', 'Ironclad', P, 10, ['armor', 'offHand', 'helm'], {'armor': [25, 45]}),
    affix('robust', 'Robust', P, 5, ANY, {'maxHp': [25, 45]}),
    affix('titans', "Titan's", P, 10, ['armor', 'helm', 'belt', 'amulet', 'offHand'], {'maxHp': [45, 70]}),
    affix('blazing', 'Blazing', P, 6, ['mainHand', 'gloves', 'ring', 'amulet', 'charm'], {'fireDamage': [3, 7]}, ['fire']),
    affix('infernal', 'Infernal', P, 10, ['mainHand', 'gloves', 'ring', 'amulet'], {'fireDamage': [6, 12]}, ['fire']),
    affix('glacial', 'Glacial', P, 8, ['mainHand', 'ring', 'amulet', 'charm'], {'coldDamage': [3, 7]}, ['cold']),
    affix('thundering', 'Thundering', P, 8, ['mainHand', 'gloves', 'ring', 'amulet', 'charm'], {'lightningDamage': [4, 12]}, ['lightning']),
    affix('pestilent', 'Pestilent', P, 8, ['mainHand', 'ring', 'amulet', 'charm'], {'poisonDamage': [3, 8]}, ['poison']),
    affix('barbed', 'Barbed', P, 7, ['mainHand', 'gloves', 'charm'], {'bleedChance': [12, 20]}, ['bleed']),
    affix('thorned', 'Thorned', P, 8, ['armor', 'offHand', 'helm'], {'thorns': [3, 7]}, ['thorns']),
    affix('sweeping', 'Sweeping', P, 9, ['mainHand'], {'cleave': [25, 45]}, ['area']),
    # ---- prefixes: new kinds
    affix('hallowed', 'Hallowed', P, 3, ['mainHand', 'offHand', 'amulet'], {'holyDamage': [1, 3]}, ['holy']),
    affix('sanctified', 'Sanctified', P, 8, ['mainHand', 'offHand', 'amulet'], {'holyDamage': [3, 7]}, ['holy']),
    affix('arcane', 'Arcane', P, 4, ['mainHand', 'offHand', 'amulet', 'ring', 'charm'], {'elementalBonus': [5, 12]}),
    affix('sorcerous', 'Sorcerous', P, 10, ['mainHand', 'offHand', 'amulet'], {'elementalBonus': [12, 25]}),
    affix('smoldering', 'Smoldering', P, 4, ['mainHand', 'gloves', 'amulet', 'charm'], {'burnPower': [10, 25]}, ['fire']),
    affix('festering', 'Festering', P, 4, ['mainHand', 'gloves', 'amulet', 'charm'], {'poisonPower': [10, 25]}, ['poison']),
    affix('hemorrhaging', 'Hemorrhaging', P, 5, ['mainHand', 'gloves', 'amulet', 'charm'], {'bleedPower': [10, 25]}, ['bleed']),
    affix('far_sighted', 'Far-Sighted', P, 5, ['mainHand', 'offHand'], {'distance': [0.25, 0.5]}, ['ranged'], looks=['bow', 'quiver']),
    affix('stonehide', 'Stonehide', P, 8, ['armor', 'offHand', 'helm', 'belt'], {'damageTaken': [-6, -3]}),
    # ---- suffixes: higher tiers
    affix('of_swiftness', 'of Swiftness', S, 8, ['mainHand', 'gloves', 'boots', 'ring'], {'attackSpeed': [0.1, 0.2]}, ['speed']),
    affix('of_deadliness', 'of Deadliness', S, 8, ['helm', 'gloves', 'ring', 'amulet', 'mainHand'], {'critChance': [5, 9]}, ['crit']),
    affix('of_carnage', 'of Carnage', S, 10, ['mainHand', 'amulet'], {'critMultiplier': [25, 50]}, ['crit']),
    affix('of_the_vampire', 'of the Vampire', S, 9, ['mainHand', 'gloves', 'ring', 'amulet'], {'lifeSteal': [5, 9]}),
    affix('of_the_bulwark', 'of the Bulwark', S, 7, ['offHand'], {'blockChance': [8, 14]}, ['block']),
    affix('of_the_wind', 'of the Wind', S, 8, ['boots', 'belt', 'armor'], {'dodgeChance': [6, 11]}),
    affix('of_the_giant', 'of the Giant', S, 9, ['armor', 'belt', 'amulet', 'helm'], {'maxHp': [40, 70]}),
    affix('of_the_yeti', 'of the Yeti', S, 1, ANY, {'coldResist': [10, 25]}),
    affix('of_grounding', 'of Grounding', S, 1, ANY, {'lightningResist': [10, 25]}),
    affix('of_the_phoenix', 'of the Phoenix', S, 8, ARMOUR + JEWEL + ['charm'], {'fireResist': [25, 40]}),
    affix('of_the_glacier', 'of the Glacier', S, 8, ARMOUR + JEWEL + ['charm'], {'coldResist': [25, 40]}),
    affix('of_the_thunderhead', 'of the Thunderhead', S, 8, ARMOUR + JEWEL + ['charm'], {'lightningResist': [25, 40]}),
    affix('of_the_cobra', 'of the Cobra', S, 8, ARMOUR + JEWEL + ['charm'], {'poisonResist': [25, 40]}),
    affix('of_the_prism', 'of the Prism', S, 11, ['armor', 'offHand', 'amulet', 'ring', 'charm'], ALL_RES([12, 20])),
    affix('of_regeneration', 'of Regeneration', S, 5, ['armor', 'helm', 'belt', 'amulet', 'ring'], {'lifeRegen': [0.2, 0.4]}),
    affix('of_the_whale', 'of the Whale', S, 7, ['armor', 'belt', 'helm', 'amulet'], {'lifeBonus': [5, 10]}),
    # ---- suffixes with triggers ({value} rolls)
    affix('of_frostbite', 'of Frostbite', S, 3, ['mainHand', 'gloves'], tags=['cold'], trig=roll_trigger(hit(4), status('chill', 1), [1, 2])),
    affix('of_sparks', 'of Sparks', S, 3, ['mainHand', 'gloves', 'ring'], tags=['lightning', 'crit'], trig=roll_trigger(crit(), dmg('lightning', 1), [8, 18])),
    affix('of_venom', 'of Venom', S, 3, ['mainHand', 'gloves'], tags=['poison'], trig=roll_trigger(hit(3), status('poison', 1), [2, 3])),
    affix('of_the_pyre', 'of the Pyre', S, 7, ['mainHand'], tags=['fire', 'area'], trig=roll_trigger(hit(5), dmg('fire', 1, area=True), [8, 16])),
    affix('of_thunder', 'of Thunder', S, 6, ['mainHand', 'amulet'], tags=['lightning'], trig=roll_trigger(every(6), dmg('lightning', 1), [10, 22])),
    affix('of_smiting', 'of Smiting', S, 4, ['mainHand', 'offHand'], tags=['holy'], trig=roll_trigger(hit(4), dmg('holy', 1), [6, 14])),
    affix('of_the_bastion', 'of the Bastion', S, 5, ['offHand', 'armor'], trig=roll_trigger(start(), barrier(1), [5, 12])),
    affix('of_stoneskin', 'of Stoneskin', S, 4, ['armor', 'helm'], trig=roll_trigger(below(50), buff('armor', 1, 8), [15, 35])),
    affix('of_spite', 'of Spite', S, 4, ['offHand'], tags=['block', 'bleed'], trig=roll_trigger(block(), status('bleed', 1), [1, 2])),
    affix('of_shadows', 'of Shadows', S, 5, ['boots', 'armor'], trig=roll_trigger(dodge(), buff('damageBonus', 1, 4), [10, 20])),
    affix('of_the_fox', 'of the Fox', S, 3, ['boots'], trig=roll_trigger(dodge(), dmg('physical', 1), [6, 14])),
    affix('of_mending', 'of Mending', S, 6, ['belt', 'amulet', 'ring'], trig=roll_trigger(every(10), heal(1), [2, 4])),
    affix('of_the_wolf', 'of the Wolf', S, 3, ['helm', 'gloves'], trig=roll_trigger(start(), buff('damageBonus', 1, 8), [10, 25])),
    affix('of_the_cheetah', 'of the Cheetah', S, 5, ['boots'], tags=['speed'], trig=roll_trigger(start(), buff('attackSpeed', 1, 6), [0.2, 0.4])),
    affix('of_withering', 'of Withering', S, 5, ['mainHand', 'amulet'], tags=['curse'], trig=roll_trigger(hit(5), curse('armor', 1, 5), [8, 20])),
    affix('of_weakness', 'of Weakness', S, 6, ['helm', 'amulet'], tags=['curse'], trig=roll_trigger(start(), curse('damageBonus', 1, 10), [10, 20])),
    affix('of_the_sanctuary', 'of the Sanctuary', S, 6, ['amulet', 'armor'], trig=roll_trigger(stacks(['bleed', 'poison'], 4), heal(1), [4, 8])),
    affix('of_cinders', 'of Cinders', S, 4, ['armor', 'helm'], tags=['fire'], trig=roll_trigger(applied('burn'), dmg('fire', 1), [5, 12])),
    affix('of_the_butcher', 'of the Butcher', S, 6, ['mainHand'], trig=roll_trigger(hit(4), dmg('physical', 1), [10, 20])),
    affix('of_the_lamprey', 'of the Lamprey', S, 8, ['ring', 'amulet'], tags=['poison'], trig=roll_trigger(every(8), dmg('poison', 1, drain=50), [8, 16])),
    affix('of_warding_light', 'of Warding Light', S, 8, ['offHand', 'helm'], trig=roll_trigger(below(35), barrier(1), [10, 20])),
    affix('of_tremors', 'of Tremors', S, 7, ['mainHand'], trig=roll_trigger(hit(6), status('stun', 1), [1, 1])),
    affix('of_kindling', 'of Kindling', S, 3, ['gloves', 'ring'], tags=['fire', 'crit'], trig=roll_trigger(crit(), status('burn', 1), [1, 2])),
    affix('of_ruin', 'of Ruin', S, 10, ['mainHand'], tags=['fire', 'area'], trig=roll_trigger(every(7), dmg('fire', 1, area=True), [10, 20])),
    affix('of_the_glacier_heart', 'of the Glacier Heart', S, 6, ['helm', 'armor'], tags=['cold'], trig=roll_trigger(applied('chill'), buff('armor', 1, 5), [10, 25])),
]

# How often affixes roll (default 10): niche ones less often, so new kinds add variety without watering down
# every rare. Applied to old affixes too.
AFFIX_WEIGHTS = {
    **{k: 4 for k in ('of_the_salamander', 'of_the_viper', 'of_the_yeti', 'of_grounding', 'of_the_phoenix', 'of_the_glacier',
                      'of_the_thunderhead', 'of_the_cobra')},
    'of_resistance': 6, 'of_the_prism': 6,
    'hallowed': 6, 'sanctified': 6, 'arcane': 7, 'sorcerous': 7, 'smoldering': 5, 'festering': 5, 'hemorrhaging': 5,
    'stonehide': 6, 'of_regeneration': 6, 'of_the_whale': 6,
    **{a['id']: 5 for a in AFFIXES if 'trigger' in a},
}

# ======================================================================= fixed designs: uniques, set pieces, Corrupted

def _all_bases():
    have = {b['id']: b for b in json.load(open(os.path.join(DATA, 'bases.json')))}
    have.update({b['id']: b for b in BASES})
    return have


ALL_BASES = _all_bases()

TAG_OF = {
    'fireDamage': 'fire', 'burnPower': 'fire', 'coldDamage': 'cold', 'lightningDamage': 'lightning', 'poisonDamage': 'poison',
    'poisonPower': 'poison', 'bleedChance': 'bleed', 'bleedPower': 'bleed', 'thorns': 'thorns', 'blockChance': 'block',
    'attackSpeed': 'speed', 'critChance': 'crit', 'critMultiplier': 'crit', 'holyDamage': 'holy', 'distance': 'ranged', 'cleave': 'area',
}
TAG_OF_DAMAGE = {'fire': 'fire', 'cold': 'cold', 'lightning': 'lightning', 'poison': 'poison', 'holy': 'holy'}


def _tags(stats, triggers, rules):
    tags = []
    def add(t):
        if t and t not in tags:
            tags.append(t)
    for k, v in stats.items():
        if v > 0:
            add(TAG_OF.get(k))
    for t in triggers:
        e = t['effect']
        if e['do'] == 'damage':
            add(TAG_OF_DAMAGE.get(e['type']))
            if e.get('area'):
                add('area')
        if e['do'] == 'applyStatus':
            add({'burn': 'fire', 'chill': 'cold', 'poison': 'poison', 'bleed': 'bleed'}.get(e['status']))
        if e['do'] == 'curse':
            add('curse')
        if t['when']['on'] == 'crit':
            add('crit')
        if t['when']['on'] == 'block':
            add('block')
    for r in rules:
        add({'convertFire': 'fire', 'convertCold': 'cold', 'convertLightning': 'lightning', 'convertPoison': 'poison', 'convertHoly': 'holy'}.get(r))
    return tags


def fixed(rarity, id, name, base_id, lvl, stats, triggers=(), rules=(), plus=None, classes=None, set_=None):
    b = ALL_BASES[base_id]
    assert lvl >= b['levelReq'], f"{id}: level {lvl} below its base's {b['levelReq']}"
    item = {'id': id, 'name': name, 'slot': b['slot'], 'rarity': rarity, 'levelReq': lvl, 'base': base_id,
            'tags': _tags(stats, list(triggers), list(rules)), 'stats': stats}
    if triggers:
        item['triggers'] = list(triggers)
    if rules:
        item['rules'] = list(rules)
    if plus:
        item['plusSkills'] = plus
    if classes:
        item['classes'] = classes
    if set_:
        item['set'] = set_
    return item


def scaled(stats, factor):
    """Multiplies stats, keeping whole numbers whole and decimals to 2 places."""
    return {k: (round(v * factor) if float(v).is_integer() else round(v * factor, 2)) for k, v in stats.items()}


def U(id, name, base_id, lvl, stats, *a, **k):
    # Uniques that aren't weapons are written plain and come out 35% stronger, to stand level with a rare
    # (the bot's gear score put them below one before).
    if ALL_BASES[base_id]['slot'] != 'mainHand':
        stats = scaled(stats, 1.35)
    return fixed('unique', id, name, base_id, lvl, stats, *a, **k)


T = trigger
R = ['reaver']
HU = ['huntress']
PY = ['pyromancer']
GC = ['gravecaller']
TE = ['templar']
SB = ['shadowblade']

UNIQUES = [
    # ---------------- Reaver (Bloodlust, Warlord, Ironhide)
    U('gorefang', 'Gorefang', 'double_axe', 8, {'damageBonus': 40, 'bleedChance': 20, 'lifeSteal': 4},
      [T(hit(4), status('bleed', 2))], plus={'bloodlust': 1}, classes=R),
    U('the_widowmaker', 'The Widowmaker', 'giant_axe', 11, {'damageBonus': 55, 'critMultiplier': 30, 'cleave': 25},
      [T(crit(), dmg('physical', 30, area=True))], plus={'warlord': 1}, classes=R),
    U('bulwark_of_the_bloodied', 'Bulwark of the Bloodied', 'tower_shield', 9, {'armor': 25, 'blockChance': 6, 'thorns': 5},
      [T(block(), heal(2))], plus={'ironhide': 2}, classes=R),
    U('helm_of_the_ravager', 'Helm of the Ravager', 'great_helm', 6, {'maxHp': 30, 'damageBonus': 15},
      [T(below(50), buff('damageBonus', 30, 8))], plus={'bloodlust': 1}, classes=R),
    U('warmongers_girdle', "Warmonger's Girdle", 'war_belt', 5, {'maxHp': 35, 'armor': 10, 'critChance': 3}, plus={'warlord': 1}, classes=R),
    U('talisman_of_the_red_hunt', 'Talisman of the Red Hunt', 'amulet', 10, {'lifeSteal': 4, 'bleedPower': 25}, plus={'all': 1}, classes=R),
    # ---------------- Huntress (Archery, Venom, Wilds)
    U('heartseeker', 'Heartseeker', 'hunters_bow', 5, {'damageBonus': 35, 'critChance': 8, 'distance': 0.5},
      [T(crit(), dmg('physical', 14))], plus={'archery': 1}),
    U('thornsong', 'Thornsong', 'gothic_bow', 12, {'damageBonus': 60, 'attackSpeed': 0.15, 'poisonDamage': 6, 'poisonPower': 25},
      [T(hit(3), status('poison', 2))], plus={'venom': 2}),
    U('stormcaller_pilum', 'Stormcaller Pilum', 'pilum', 10, {'lightningDamage': 10, 'attackSpeed': 0.1, 'damageBonus': 25},
      [T(hit(4), dmg('lightning', 18, area=True))], plus={'wilds': 1}),
    U('the_endless_quiver', 'The Endless Quiver', 'barbed_quiver', 7, {'minDamage': 3, 'maxDamage': 6, 'attackSpeed': 0.1}, plus={'archery': 1}),
    U('wolfpelt_hood', 'Wolfpelt Hood', 'skull_cap', 4, {'maxHp': 20, 'dodgeChance': 5, 'attackSpeed': 0.05}, plus={'wilds': 1}, classes=HU),
    U('amulet_of_the_silent_wood', 'Amulet of the Silent Wood', 'amulet', 9, {'critChance': 4, 'poisonResist': 20}, plus={'all': 1}, classes=HU),
    # ---------------- Pyromancer (Fire, Frost, Storm)
    U('cinderheart', 'Cinderheart', 'ember_rod', 3, {'fireDamage': 3, 'burnPower': 20},
      [T(hit(4), dmg('fire', 8))], plus={'fire': 1}),
    U('rimefang', 'Rimefang', 'battle_staff', 7, {'coldDamage': 6, 'elementalBonus': 15},
      [T(every(5), curse('attackSpeed', 0.15, 4))], plus={'frost': 1}),
    U('skyrender', 'Skyrender', 'archon_staff', 12, {'lightningDamage': 12, 'elementalBonus': 30, 'attackSpeed': 0.1},
      [T(every(4), dmg('lightning', 22, area=True))], plus={'storm': 2}),
    U('eye_of_the_pyre', 'Eye of the Pyre', 'eldritch_orb', 11, {'elementalBonus': 25, 'burnPower': 30, 'fireResist': 20}, plus={'fire': 2}),
    U('frostweave_mantle', 'Frostweave Mantle', 'studded_leather', 4, {'coldResist': 25, 'maxHp': 25},
      [T(below(50), barrier(15))], plus={'frost': 1}, classes=PY),
    U('circlet_of_embers', 'Circlet of Embers', 'crown', 11, {'elementalBonus': 15, 'maxHp': 30}, plus={'all': 1}, classes=PY),
    # ---------------- Gravecaller (Bone, Curses, Plague)
    U('ossuary_wand', 'Ossuary Wand', 'grim_wand', 6, {'poisonPower': 20, 'maxHp': 20},
      [T(start(), barrier(10))], plus={'bone': 1}),
    U('witherbrand', 'Witherbrand', 'lich_wand', 12, {'poisonDamage': 8, 'poisonPower': 35},
      [T(hit(3), status('poison', 2, area=True))], plus={'plague': 2}),
    U('mouth_of_mur', 'Mouth of Mur', 'demon_head', 7, {'elementalBonus': 15, 'poisonResist': 20},
      [T(start(), curse('armor', 20, 15))], plus={'curses': 1}),
    U('the_hollow_kings_head', "The Hollow King's Head", 'gargoyle_head', 11, {'maxHp': 40, 'armor': 15},
      [T(below(40), barrier(25))], plus={'bone': 2}),
    U('shroud_of_the_ninth_grave', 'Shroud of the Ninth Grave', 'breast_plate', 6, {'armor': 15, 'maxHp': 30, 'poisonResist': 25},
      plus={'curses': 1}, classes=GC),
    U('ring_of_whispers', 'Ring of Whispers', 'ring', 9, {'elementalBonus': 10, 'lifeSteal': 3}, plus={'all': 1}, classes=GC),
    # ---------------- Templar (Devotion, Bulwark, Retribution)
    U('dawnbringer', 'Dawnbringer', 'grand_scepter', 5, {'holyDamage': 6, 'damageBonus': 25},
      [T(hit(4), heal(3))], plus={'devotion': 1}),
    U('judgment', 'Judgment', 'war_scepter', 10, {'holyDamage': 12, 'damageBonus': 40, 'critChance': 5},
      [T(crit(), dmg('holy', 25))], plus={'retribution': 2}),
    U('the_unbroken_vow', 'The Unbroken Vow', 'aegis', 10, {'blockChance': 8, 'armor': 25},
      [T(block(), dmg('holy', 12))], plus={'bulwark': 2}),
    U('sanctum_plate', 'Sanctum Plate', 'gothic_plate', 11, {'armor': 40, 'maxHp': 50, 'damageTaken': -6}, plus={'bulwark': 1}, classes=TE),
    U('gauntlets_of_the_penitent', 'Gauntlets of the Penitent', 'heavy_gloves', 4, {'holyDamage': 3, 'attackSpeed': 0.08},
      plus={'retribution': 1}, classes=TE),
    U('halo_of_the_martyr', 'Halo of the Martyr', 'crown', 11, {'maxHp': 35, 'lifeRegen': 0.5}, plus={'all': 1}, classes=TE),
    # ---------------- Shadowblade (Assassination, Shadows, Traps)
    U('whisper', 'Whisper', 'blade_talon', 5, {'critChance': 8, 'critMultiplier': 30},
      [T(crit(), status('bleed', 2))], plus={'assassination': 1}),
    U('nightfall', 'Nightfall', 'scissors_katar', 9, {'attackSpeed': 0.15, 'damageBonus': 40, 'poisonDamage': 5},
      [T(dodge(), dmg('physical', 20))], plus={'shadows': 2}),
    U('the_last_breath', 'The Last Breath', 'runic_talon', 12, {'damageBonus': 55, 'critChance': 10, 'critMultiplier': 40},
      [T(hit(5), dmg('physical', 40))], plus={'assassination': 2}),
    U('veilwalker_boots', 'Veilwalker Boots', 'war_boots', 10, {'dodgeChance': 8, 'attackSpeed': 0.1}, plus={'shadows': 1}, classes=SB),
    U('trappers_sash', "Trapper's Sash", 'mesh_belt', 4, {'maxHp': 20, 'fireDamage': 2}, plus={'traps': 1}, classes=SB),
    U('cowl_of_the_unseen', 'Cowl of the Unseen', 'death_mask', 9, {'dodgeChance': 5, 'critChance': 4}, plus={'all': 1}, classes=SB),
    # ---------------- for anyone
    U('grudgebearer', 'Grudgebearer', 'short_sword', 2, {'damageBonus': 30, 'attackSpeed': 0.1, 'maxHp': 15},
      [T(below(50), buff('damageBonus', 25, 8))]),
    U('bitterbite', 'Bitterbite', 'kris', 5, {'poisonDamage': 4, 'critChance': 6, 'attackSpeed': 0.1},
      [T(crit(), status('poison', 3))]),
    U('kingsbane', 'Kingsbane', 'falchion', 9, {'damageBonus': 45, 'critMultiplier': 30, 'lifeSteal': 5},
      [T(hit(5), dmg('physical', 30))]),
    U('the_ashen_cleaver', 'The Ashen Cleaver', 'hand_axe', 4, {'fireDamage': 4, 'burnPower': 20, 'damageBonus': 15}, rules=['convertFire']),
    U('glaciers_edge', "Glacier's Edge", 'broadsword', 6, {'coldResist': 15, 'damageBonus': 20, 'coldDamage': 3}, rules=['convertCold']),
    U('thunderstruck', 'Thunderstruck', 'war_maul', 7, {'lightningDamage': 10, 'damageBonus': 40},
      [T(hit(4), status('stun', 1))]),
    U('earthshaker', 'Earthshaker', 'great_maul', 12, {'damageBonus': 70, 'cleave': 30, 'attackSpeed': 0.1},
      [T(hit(5), dmg('physical', 45, area=True))]),
    U('the_bonebreaker', 'The Bonebreaker', 'great_axe', 4, {'damageBonus': 35, 'maxHp': 20}, rules=['ignoreArmor']),
    U('aegis_of_embers', 'Aegis of Embers', 'kite_shield', 5, {'blockChance': 6, 'fireResist': 30},
      [T(block(), dmg('fire', 15))]),
    U('the_iron_maiden', 'The Iron Maiden', 'tower_shield', 8, {'thorns': 8, 'armor': 30},
      [T(block(), status('bleed', 2))]),
    U('gloomhelm', 'Gloomhelm', 'cap', 2, {'maxHp': 20, 'armor': 10, 'lifeRegen': 0.3}),
    U('crown_of_thorns', 'Crown of Thorns', 'skull_cap', 3, {'thorns': 4, 'maxHp': 20, 'damageTaken': -3}),
    U('mantle_of_the_wolf', 'Mantle of the Wolf', 'studded_leather', 3, {'attackSpeed': 0.1, 'dodgeChance': 6, 'maxHp': 20}),
    U('hellforge_mail', 'Hellforge Mail', 'chain_mail', 5, {'armor': 30, 'fireResist': 25},
      [T(applied('burn'), dmg('fire', 12, area=True))]),
    U('the_gravewatch', 'The Gravewatch', 'gothic_plate', 12, {'armor': 50, 'maxHp': 60, 'lifeBonus': 10, 'thorns': 5}),
    U('bloodfist', 'Bloodfist', 'leather_gloves', 2, {'lifeSteal': 3, 'bleedChance': 10, 'attackSpeed': 0.05}),
    U('hands_of_the_storm', 'Hands of the Storm', 'war_gauntlets', 10, {'lightningDamage': 8, 'attackSpeed': 0.1, 'critChance': 4}),
    U('deathgrip', 'Deathgrip', 'gauntlets', 7, {'critMultiplier': 25, 'critChance': 4, 'damageBonus': 10}),
    U('gravebound_cord', 'Gravebound Cord', 'sash', 2, {'maxHp': 25, 'poisonResist': 20, 'lifeRegen': 0.2}),
    U('wanderers_stride', "Wanderer's Stride", 'boots', 2, {'dodgeChance': 5, 'attackSpeed': 0.05, 'fireResist': 10, 'coldResist': 10}),
    U('ironstride_greaves', 'Ironstride Greaves', 'greaves', 6, {'armor': 15, 'maxHp': 25, 'damageTaken': -4}),
    U('band_of_the_ember_lord', 'Band of the Ember Lord', 'ring', 6, {'fireDamage': 6, 'elementalBonus': 10, 'fireResist': 15}),
    U('ouroboros', 'Ouroboros', 'ring', 10, {'lifeSteal': 5, 'maxHp': 30},
      [T(every(8), heal(4))]),
    U('the_eye_of_vigil', 'The Eye of Vigil', 'amulet', 7, {'critChance': 6, **ALL_RES(15)}),
    U('the_ember_of_ages', 'The Ember of Ages', 'grand_charm', 10, {'elementalBonus': 10, 'maxHp': 25, **ALL_RES(8)}),
]

# ---------------- sets: 2 per class, an early one of 3 pieces and a late one of 4

SETS = []
SET_ITEMS = []


def make_set(id, name, class_id, pieces, bonuses):
    """pieces: (id, name, base, level, stats[, triggers]); bonuses: (pieces worn, stats, triggers, plusSkills)."""
    ids = []
    for p in pieces:
        pid, pname, pbase, plvl, pstats = p[:5]
        trig = p[5] if len(p) > 5 else ()
        # A piece alone should hold its own against a rare of its level (checked with the bot's gear score):
        # weapons 40% above the listed numbers, everything else 90% (a rare's 3-5 affixes are a lot on armour).
        strong = scaled(pstats, 1.4 if ALL_BASES[pbase]['slot'] == 'mainHand' else 1.9)
        SET_ITEMS.append(fixed('set', pid, pname, pbase, plvl, strong, trig, set_=id))
        ids.append(pid)
    out = []
    for n, stats, trig, plus in bonuses:
        b = {'pieces': n}
        if stats:
            b['stats'] = stats
        if trig:
            b['triggers'] = trig
        if plus:
            b['plusSkills'] = plus
        out.append(b)
    SETS.append({'id': id, 'name': name, 'classId': class_id, 'pieces': ids, 'bonuses': out})


make_set('bloodmoon_raiment', 'Bloodmoon Raiment', 'reaver', [
    ('bloodmoon_visor', 'Bloodmoon Visor', 'cap', 2, {'maxHp': 15, 'bleedChance': 5}),
    ('bloodmoon_harness', 'Bloodmoon Harness', 'leather_armor', 3, {'armor': 12, 'lifeSteal': 2}),
    ('bloodmoon_grips', 'Bloodmoon Grips', 'leather_gloves', 4, {'attackSpeed': 0.08, 'bleedChance': 5}),
], [(2, {'bleedChance': 10, 'lifeSteal': 3}, None, None),
    (3, {'bleedPower': 40}, [T(hit(4), status('bleed', 2))], {'bloodlust': 1})])

make_set('the_iron_legion', 'The Iron Legion', 'reaver', [
    ('legion_plate', 'Legion Plate', 'plate_mail', 8, {'armor': 20, 'maxHp': 25}),
    ('legion_wall', 'Legion Wall', 'tower_shield', 9, {'blockChance': 5, 'thorns': 3}),
    ('legion_helm', 'Legion Helm', 'great_helm', 8, {'armor': 10, 'maxHp': 20}),
    ('legion_girdle', 'Legion Girdle', 'plated_belt', 9, {'maxHp': 25, 'fireResist': 15}),
], [(2, {'armor': 30, 'maxHp': 40}, None, None),
    (3, {'damageTaken': -8, 'thorns': 6}, None, None),
    (4, None, [T(below(40), barrier(30))], {'ironhide': 2})])

make_set('fenstalker', 'Fenstalker', 'huntress', [
    ('fenstalker_jerkin', 'Fenstalker Jerkin', 'studded_leather', 3, {'maxHp': 20, 'poisonResist': 15}),
    ('fenstalker_boots', 'Fenstalker Boots', 'boots', 2, {'dodgeChance': 4, 'attackSpeed': 0.05}),
    ('fenstalker_quiver', 'Fenstalker Quiver', 'quiver', 2, {'poisonDamage': 2, 'critChance': 2}),
], [(2, {'poisonDamage': 3, 'dodgeChance': 4}, None, None),
    (3, {'poisonPower': 30}, [T(hit(3), status('poison', 2))], {'venom': 1})])

make_set('the_storm_hunt', 'The Storm Hunt', 'huntress', [
    ('stormhunt_longbow', 'Stormhunt Longbow', 'long_bow', 8, {'lightningDamage': 6, 'damageBonus': 25}),
    ('stormhunt_quiver', 'Stormhunt Quiver', 'barbed_quiver', 8, {'attackSpeed': 0.08, 'lightningDamage': 3}),
    ('stormhunt_hood', 'Stormhunt Hood', 'death_mask', 9, {'critChance': 4, 'lightningResist': 20}),
    ('stormhunt_gloves', 'Stormhunt Gloves', 'war_gauntlets', 10, {'attackSpeed': 0.08, 'maxHp': 20}),
], [(2, {'lightningDamage': 6, 'critChance': 4}, None, None),
    (3, {'distance': 0.5, 'attackSpeed': 0.1}, None, None),
    (4, None, [T(crit(), dmg('lightning', 20, area=True))], {'archery': 2})])

make_set('embersworn', 'Embersworn', 'pyromancer', [
    ('embersworn_rod', 'Embersworn Rod', 'ember_rod', 2, {'fireDamage': 2, 'burnPower': 10}),
    ('embersworn_orb', 'Embersworn Orb', 'smoldering_orb', 2, {'fireResist': 15, 'maxHp': 15}),
    ('embersworn_sash', 'Embersworn Sash', 'sash', 3, {'maxHp': 20, 'elementalBonus': 5}),
], [(2, {'fireDamage': 3, 'fireResist': 15}, None, None),
    (3, {'burnPower': 30}, [T(every(5), dmg('fire', 12, area=True))], {'fire': 1})])

make_set('the_rime_conclave', 'The Rime Conclave', 'pyromancer', [
    ('conclave_diadem', 'Conclave Diadem', 'crown', 11, {'coldResist': 20, 'elementalBonus': 8}),
    ('conclave_robes', 'Conclave Robes', 'breast_plate', 9, {'maxHp': 30, 'coldDamage': 3}),
    ('conclave_mitts', 'Conclave Mitts', 'war_gauntlets', 10, {'coldDamage': 4, 'attackSpeed': 0.06}),
    ('conclave_seal', 'Conclave Seal', 'ring', 9, {'elementalBonus': 10, 'coldResist': 15}),
], [(2, {'coldDamage': 5, 'coldResist': 20}, None, None),
    (3, {'elementalBonus': 25}, None, None),
    (4, None, [T(every(6), curse('attackSpeed', 0.2, 4, area=True))], {'frost': 2})])

make_set('ossuary_rites', 'Ossuary Rites', 'gravecaller', [
    ('rite_wand', 'Rite Wand', 'bone_wand', 2, {'poisonPower': 10, 'maxHp': 10}),
    ('rite_totem', 'Rite Totem', 'shrunken_head', 3, {'maxHp': 15, 'armor': 6}),
    ('rite_cowl', 'Rite Cowl', 'skull_cap', 3, {'maxHp': 15, 'poisonResist': 15}),
], [(2, {'maxHp': 25, 'poisonDamage': 2}, None, None),
    (3, None, [T(start(), barrier(12))], {'bone': 1})])

make_set('the_plague_synod', 'The Plague Synod', 'gravecaller', [
    ('synod_wand', 'Synod Wand', 'lich_wand', 11, {'poisonDamage': 5, 'elementalBonus': 10}),
    ('synod_idol', 'Synod Idol', 'gargoyle_head', 11, {'poisonResist': 20, 'maxHp': 20}),
    ('synod_shroud', 'Synod Shroud', 'breast_plate', 9, {'maxHp': 30, 'armor': 10}),
    ('synod_phylactery', 'Synod Phylactery', 'amulet', 10, {'poisonPower': 20, 'lifeSteal': 3}),
], [(2, {'poisonPower': 25}, None, None),
    (3, {'elementalBonus': 20, 'poisonResist': 25}, None, None),
    (4, None, [T(hit(3), status('poison', 2, area=True))], {'plague': 2})])

make_set('pilgrims_faith', "Pilgrim's Faith", 'templar', [
    ('pilgrims_mace', "Pilgrim's Mace", 'scepter', 2, {'holyDamage': 2, 'damageBonus': 10}),
    ('pilgrims_ward', "Pilgrim's Ward", 'sacred_targe', 3, {'blockChance': 4, 'maxHp': 15}),
    ('pilgrims_sandals', "Pilgrim's Sandals", 'heavy_boots', 3, {'maxHp': 15, 'lifeRegen': 0.2}),
], [(2, {'holyDamage': 3, 'blockChance': 5}, None, None),
    (3, None, [T(block(), heal(3))], {'devotion': 1})])

make_set('the_radiant_crusade', 'The Radiant Crusade', 'templar', [
    ('crusaders_scepter', "Crusader's Scepter", 'war_scepter', 9, {'holyDamage': 5, 'damageBonus': 20}),
    ('crusaders_aegis', "Crusader's Aegis", 'aegis', 10, {'blockChance': 4, 'armor': 12}),
    ('crusaders_plate', "Crusader's Plate", 'gothic_plate', 11, {'maxHp': 40, 'armor': 15}),
    ('crusaders_helm', "Crusader's Helm", 'great_helm', 9, {'maxHp': 25, 'holyDamage': 2}),
], [(2, {'holyDamage': 6, 'armor': 25}, None, None),
    (3, {'damageTaken': -6, 'blockChance': 6}, None, None),
    (4, None, [T(crit(), dmg('holy', 30, area=True))], {'retribution': 2})])

make_set('nightstalker', 'Nightstalker', 'shadowblade', [
    ('nightstalker_claw', 'Nightstalker Claw', 'katar', 2, {'critChance': 3, 'attackSpeed': 0.05}),
    ('nightstalker_wraps', 'Nightstalker Wraps', 'heavy_gloves', 3, {'critChance': 3, 'maxHp': 10}),
    ('nightstalker_treads', 'Nightstalker Treads', 'heavy_boots', 3, {'dodgeChance': 4, 'maxHp': 10}),
], [(2, {'critChance': 5, 'dodgeChance': 4}, None, None),
    (3, None, [T(dodge(), buff('damageBonus', 25, 3))], {'shadows': 1})])

make_set('the_venom_court', 'The Venom Court', 'shadowblade', [
    ('court_fang', 'Court Fang', 'scissors_katar', 9, {'poisonDamage': 4, 'damageBonus': 20}),
    ('court_mask', 'Court Mask', 'death_mask', 9, {'critChance': 3, 'poisonResist': 20}),
    ('court_slippers', 'Court Slippers', 'war_boots', 10, {'dodgeChance': 4, 'attackSpeed': 0.06}),
    ('court_signet', 'Court Signet', 'ring', 10, {'poisonPower': 15, 'critChance': 3}),
], [(2, {'poisonDamage': 5, 'attackSpeed': 0.1}, None, None),
    (3, {'poisonPower': 30, 'critChance': 5}, None, None),
    (4, None, [T(crit(), status('poison', 3, area=True))], {'assassination': 2})])

# ---------------- Corrupted: strong, with a real drawback (negative stats or a broken rule)

def C(*a, **k):
    return fixed('corrupted', *a, **k)


CORRUPTED = [
    C('bloodthirst', 'Bloodthirst', 'ring', 4, {'lifeSteal': 8, 'damageBonus': 20, 'lifeRegen': -1}),
    C('the_glass_fang', 'The Glass Fang', 'kris', 5, {'damageBonus': 60, 'critChance': 10, 'damageTaken': 20}),
    C('hungering_maw', 'Hungering Maw', 'great_axe', 4, {'damageBonus': 60, 'cleave': 30, 'lifeRegen': -0.8}),
    C('heretics_brand', "Heretic's Brand", 'amulet', 6, {'holyDamage': 8, 'elementalBonus': 20, **ALL_RES(-15)}),
    C('martyrs_chains', "Martyr's Chains", 'gothic_plate', 11, {'armor': 80, 'maxHp': 80, 'thorns': 10, 'attackSpeed': -0.2}, rules=['noDodge']),
    C('berserkers_pact', "Berserker's Pact", 'great_helm', 6, {'attackSpeed': 0.3, 'damageBonus': 25, 'armor': -20}, rules=['noBlock']),
    C('plaguebound_gauntlets', 'Plaguebound Gauntlets', 'gauntlets', 6, {'poisonDamage': 8, 'poisonPower': 40, 'poisonResist': -40}),
    C('the_hollow_crown', 'The Hollow Crown', 'crown', 11, {'lifeBonus': -20}, plus={'all': 2}),
    C('shard_of_the_void', 'Shard of the Void', 'ring', 9, {'elementalBonus': 35, 'damageTaken': 15}),
    C('unholy_aegis', 'Unholy Aegis', 'tower_shield', 8, {'blockChance': 15, 'thorns': 8}, rules=['noHealing']),
    C('deathless_boots', 'Deathless Boots', 'war_boots', 10, {'dodgeChance': 12, 'attackSpeed': 0.15, 'lifeBonus': -15}),
    C('gutripper', 'Gutripper', 'war_axe', 4, {'bleedChance': 35, 'bleedPower': 40}, rules=['noCrit']),
    C('the_executioners_oath', "The Executioner's Oath", 'falchion', 9, {'critMultiplier': 80, 'critChance': 5, 'attackSpeed': -0.15}),
    C('cursed_coil', 'Cursed Coil', 'war_belt', 5, {'maxHp': 60, 'armor': 15, 'attackSpeed': -0.15}),
    C('searing_grasp', 'Searing Grasp', 'heavy_gloves', 3, {'fireDamage': 6, 'burnPower': 30, 'fireResist': -30}),
    C('frozen_heart', 'Frozen Heart', 'amulet', 9, {'coldDamage': 8, 'coldResist': 40, 'attackSpeed': -0.15}),
    C('blade_of_the_damned', 'Blade of the Damned', 'broadsword', 6, {'damageBonus': 50, 'lifeSteal': 6, 'lifeRegen': -1}),
    C('stormbreaker', 'Stormbreaker', 'great_maul', 12, {'lightningDamage': 20, 'damageBonus': 50, 'lightningResist': -40, 'damageTaken': 10}),
    C('soulrend', 'Soulrend', 'giant_axe', 10, {'damageBonus': 80}, rules=['ignoreArmor', 'noHealing']),
    C('vampiric_shroud', 'Vampiric Shroud', 'breast_plate', 6, {'lifeSteal': 6, 'maxHp': 40, 'fireResist': -25}, rules=['noBlock']),
    C('mask_of_madness', 'Mask of Madness', 'death_mask', 8, {'damageBonus': 35, 'critChance': 8, 'damageTaken': 12}),
    C('the_bleeding_star', 'The Bleeding Star', 'ring', 7, {'bleedChance': 20, 'critChance': 6, 'maxHp': -30}),
    C('ashen_covenant', 'Ashen Covenant', 'plated_belt', 9, {'fireDamage': 6, 'elementalBonus': 15, 'coldResist': -25}, rules=['noDodge']),
    C('thornskin_hauberk', 'Thornskin Hauberk', 'chain_mail', 4, {'thorns': 12, 'armor': 20, 'attackSpeed': -0.15}),
    C('gravediggers_cleaver', "Gravedigger's Cleaver", 'double_axe', 8, {'poisonDamage': 10, 'poisonPower': 30, 'maxHp': -40}, rules=['convertPoison']),
    C('the_parasite', 'The Parasite', 'ring', 11, {'lifeSteal': 10, 'lifeRegen': 0.5, 'damageBonus': -20}),
    C('abyssal_charm', 'Abyssal Charm', 'grand_charm', 10, {'damageBonus': 15, 'elementalBonus': 15, **ALL_RES(-10)}),
    C('doomsayers_visage', "Doomsayer's Visage", 'skull_cap', 4, {'critChance': 5, 'lifeBonus': -10}, plus={'all': 1}),
    C('chains_of_the_forsaken', 'Chains of the Forsaken', 'heavy_boots', 3, {'armor': 15, 'maxHp': 30, 'damageTaken': -8, 'attackSpeed': -0.1}, rules=['noDodge']),
    C('hand_of_ruin', 'Hand of Ruin', 'war_gauntlets', 10, {'damageBonus': 30, 'attackSpeed': 0.15}, rules=['noHealing']),
    C('the_sunken_idol', 'The Sunken Idol', 'tower_shield', 8, {'coldDamage': 6, 'blockChance': 10, 'lightningResist': -30}, rules=['convertCold']),
]

# ======================================================================= runes (13 new; 25 in all)

def rune(id, name, lvl, weapon, armor, lore):
    return {'id': id, 'name': name, 'levelReq': lvl, 'weapon': weapon, 'armor': armor, 'lore': lore}


RUNES = [
    rune('skar', 'Skar', 3, {'bleedPower': 15}, {'armor': 8}, 'Skar is the first cut of the tide. Zeth drinks what it spills.'),
    rune('uln', 'Uln', 4, {'holyDamage': 2}, {'maxHp': 12}, 'Uln is dawn twice over, with Vor between the lights. Grael sits with it at the sickbed.'),
    rune('thren', 'Thren', 6, {'elementalBonus': 8}, {'lifeRegen': 0.2}, 'Thren guards both doors of the arcane, and Ilm stands in the hall.'),
    rune('cael', 'Cael', 6, {'coldDamage': 3}, {'damageTaken': -2}, 'Cael binds what Wyrd keeps, in a blade or in a mantle.'),
    rune('oru', 'Oru', 7, {'poisonPower': 15}, {'poisonResist': 15}, 'Oru is the root under the witch\'s garden: Mur waters it.'),
    rune('brak', 'Brak', 8, {'minDamage': 2, 'maxDamage': 4}, {'thorns': 4}, 'Brak builds walls of thorns with Dren for mortar, and ruins with Ossa.'),
    rune('siv', 'Siv', 9, {'attackSpeed': 0.08}, {'dodgeChance': 4}, 'Siv runs ahead of the hunt, and hides behind Bael in the veil.'),
    rune('hask', 'Hask', 9, {'burnPower': 20}, {'fireResist': 15}, 'Hask is the brand between two ashes; Ash wards with it too.'),
    rune('nim', 'Nim', 10, {'critChance': 4}, {'blockChance': 5}, 'Nim lies between Siv and Keth when the moon hunts, and in the silence.'),
    rune('zeth', 'Zeth', 11, {'lifeSteal': 4}, {'lifeBonus': 5}, 'Zeth seals every covenant, at the first word and the last.'),
    rune('graw', 'Graw', 12, {'damageBonus': 15}, {'armor': 20}, 'Graw is the ruin that begins things, and the bastion that ends them.'),
    rune('ilm', 'Ilm', 13, {'elementalBonus': 15}, ALL_RES(10), 'Ilm finishes the silence that Morv begins.'),
    rune('quor', 'Quor', 14, {'critMultiplier': 25}, {'maxHp': 50}, 'Quor is the last word spoken over the dead.'),
]

# ======================================================================= runewords (24 new; 30 in all)

def word(id, name, category, runes, lvl, stats, triggers=(), rules=()):
    w = {'id': id, 'name': name, 'category': category, 'runes': runes, 'levelReq': lvl, 'stats': stats}
    if triggers:
        w['triggers'] = list(triggers)
    if rules:
        w['rules'] = list(rules)
    return w


RUNEWORDS = [
    # weapons
    word('stormsong', 'Stormsong', 'weapon', ['sorn', 'dren'], 6, {'lightningDamage': 10, 'attackSpeed': 0.1}, [T(hit(4), dmg('lightning', 15, area=True))]),
    word('hush', 'Hush', 'weapon', ['ix', 'siv'], 10, {'critChance': 6, 'critMultiplier': 25}, [T(crit(), status('bleed', 2))]),
    word('pyrebrand', 'Pyrebrand', 'weapon', ['ash', 'hask', 'ash'], 10, {'fireDamage': 8, 'burnPower': 40}, [T(hit(3), status('burn', 2))]),
    word('frostbind', 'Frostbind', 'weapon', ['wyrd', 'cael'], 7, {'coldDamage': 7}, [T(every(5), curse('attackSpeed', 0.2, 4))]),
    word('bloodtide', 'Bloodtide', 'weapon', ['skar', 'keth', 'zeth'], 12, {'bleedChance': 25, 'bleedPower': 35, 'lifeSteal': 4}),
    word('dawnlight', 'Dawnlight', 'weapon', ['uln', 'vor', 'uln'], 5, {'holyDamage': 6, 'damageBonus': 15}, [T(hit(5), heal(2))]),
    word('witchroot', 'Witchroot', 'weapon', ['mur', 'oru'], 8, {'poisonDamage': 6, 'poisonPower': 30}, [T(crit(), status('poison', 3))]),
    word('ruin', 'Ruin', 'weapon', ['graw', 'brak', 'ossa'], 13, {'damageBonus': 45, 'minDamage': 3, 'maxDamage': 6}, [T(hit(5), dmg('physical', 35, area=True))]),
    word('silence', 'Silence', 'weapon', ['morv', 'nim', 'morv', 'ilm'], 14, {'elementalBonus': 25, 'critChance': 6, 'cleave': 20, 'attackSpeed': 0.1},
         [T(every(6), dmg('lightning', 30, area=True))]),
    word('thunderclap', 'Thunderclap', 'weapon', ['sorn', 'brak', 'sorn'], 9, {'lightningDamage': 12}, [T(hit(4), status('stun', 1))]),
    word('arcanum', 'Arcanum', 'weapon', ['thren', 'ilm', 'thren'], 13, {'elementalBonus': 40, 'maxHp': 20}),
    word('hunters_moon', "Hunter's Moon", 'weapon', ['siv', 'nim', 'keth'], 11, {'attackSpeed': 0.15, 'critChance': 6, 'bleedChance': 15}),
    word('gravebloom', 'Gravebloom', 'weapon', ['oru', 'grael', 'mur'], 9, {'poisonDamage': 8, 'lifeSteal': 4}),
    word('sundering', 'Sundering', 'weapon', ['brak', 'ix'], 9, {'damageBonus': 20}, rules=['ignoreArmor']),
    word('requiem', 'Requiem', 'weapon', ['dren', 'morv', 'dren'], 11, {'attackSpeed': 0.2, 'cleave': 25}),
    # armour, helms and shields
    word('bastion', 'Bastion', 'armor', ['vor', 'graw'], 12, {'armor': 40, 'damageTaken': -6, 'maxHp': 30}),
    word('ember_ward', 'Ember Ward', 'armor', ['ash', 'hask'], 9, {'fireResist': 35}, [T(applied('burn'), dmg('fire', 20, area=True))]),
    word('wintermantle', 'Wintermantle', 'armor', ['wyrd', 'cael', 'wyrd'], 7, {'coldResist': 35, 'armor': 20}, [T(below(50), barrier(15))]),
    word('sanctuary', 'Sanctuary', 'armor', ['uln', 'grael'], 6, {'maxHp': 40, 'lifeRegen': 0.4}),
    word('shadowveil', 'Shadowveil', 'armor', ['siv', 'bael'], 9, {'dodgeChance': 10}, [T(dodge(), dmg('physical', 15))]),
    word('thornwall', 'Thornwall', 'armor', ['brak', 'dren', 'brak'], 8, {'thorns': 12, 'armor': 15}),
    word('covenant', 'Covenant', 'armor', ['zeth', 'keth', 'zeth'], 11, {'lifeBonus': 12, 'maxHp': 30}),
    word('stormwall', 'Stormwall', 'armor', ['sorn', 'ix', 'sorn'], 7, {'lightningResist': 35, 'blockChance': 8}, [T(block(), dmg('lightning', 18))]),
    word('last_rites', 'Last Rites', 'armor', ['morv', 'ossa', 'quor'], 14, {'maxHp': 60, **ALL_RES(15)}, [T(below(30), heal(25))]),
]

# ======================================================================= relics (24 new; 30 in all). Single use: each fires once.

def relic(id, name, when, effect):
    t = trigger(when, effect)
    return {'id': id, 'name': name, 'trigger': t}


RELICS = [
    relic('phial_of_fury', 'Phial of Fury', below(50), buff('damageBonus', 40, 8)),
    relic('ward_of_bones', 'Ward of Bones', start(), barrier(20)),
    relic('ember_flask', 'Ember Flask', start(), dmg('fire', 30, area=True)),
    relic('thunder_jar', 'Thunder Jar', below(70), dmg('lightning', 45, area=True)),
    relic('hunters_snare', "Hunter's Snare", start(), status('chill', 3)),
    relic('venom_sac', 'Venom Sac', start(), status('poison', 6, area=True)),
    relic('leech_totem', 'Leech Totem', below(40), dmg('poison', 40, drain=100)),
    relic('smelling_salts', 'Smelling Salts', applied('stun'), immune('stun', 6)),
    relic('antivenom', 'Antivenom', stacks(['poison'], 4), immune('poison', 6)),
    relic('tourniquet', 'Tourniquet', stacks(['bleed'], 4), immune('bleed', 6)),
    relic('warming_stone', 'Warming Stone', applied('chill'), immune('chill', 6)),
    relic('lightning_rod', 'Lightning Rod', start(), buff('lightningResist', 40, 15)),
    relic('salamander_scale', 'Salamander Scale', start(), buff('fireResist', 40, 15)),
    relic('yeti_pelt', 'Yeti Pelt', start(), buff('coldResist', 40, 15)),
    relic('hags_finger', "Hag's Finger", start(), curse('armor', 25, 10)),
    relic('cracked_hourglass', 'Cracked Hourglass', start(), curse('attackSpeed', 0.3, 6)),
    relic('war_horn', 'War Horn', start(), buff('damageBonus', 25, 10)),
    relic('smoke_bomb', 'Smoke Bomb', below(50), buff('dodgeChance', 30, 5)),
    relic('iron_tincture', 'Iron Tincture', below(50), buff('armor', 40, 10)),
    relic('martyrs_relic', "Martyr's Relic", below(25), barrier(40)),
    relic('bloodstone', 'Bloodstone', crit(), heal(10)),
    relic('holy_symbol', 'Holy Symbol', start(), dmg('holy', 40)),
    relic('grave_dust', 'Grave Dust', below(60), curse('damageBonus', 30, 8)),
    relic('assassins_mark', "Assassin's Mark", crit(), dmg('physical', 50)),
]

# ======================================================================= writing

def load(name):
    with open(os.path.join(DATA, name)) as f:
        return json.load(f)


def merge(old, new):
    """Replaces entries with the same id, appends the rest, keeps the order."""
    by_id = {e['id']: e for e in new}
    out = [by_id.pop(e['id'], e) for e in old]
    return out + [e for e in new if e['id'] in by_id]


def inline(v):
    """One-line JSON with spaces inside braces, the style of runes.json and runewords.json."""
    if isinstance(v, dict):
        return '{ ' + ', '.join(f'{json.dumps(k)}: {inline(x)}' for k, x in v.items()) + ' }' if v else '{}'
    if isinstance(v, list):
        return '[' + ', '.join(inline(x) for x in v) + ']'
    return json.dumps(v, ensure_ascii=False)


def write(name, text):
    json.loads(text)
    with open(os.path.join(DATA, name), 'w') as f:
        f.write(text)


def write_indent(name, entries, compact_size=()):
    text = json.dumps(entries, indent=2, ensure_ascii=False) + '\n'
    # Keep the one-line sizes the charms were written with.
    for id_ in compact_size:
        head = f'"id": "{id_}",'
        i = text.index(head)
        j = text.index('"size": [', i)
        k = text.index(']', j)
        text = text[:j] + '"size": [' + ', '.join(x.strip() for x in text[j + 9:k].split(',')) + text[k:]
    write(name, text)


def write_runes(entries):
    write('runes.json', '[\n' + ',\n'.join('  ' + inline(r) for r in entries) + '\n]\n')


def write_runewords(entries):
    blocks = []
    for w in entries:
        head = ', '.join(f'{json.dumps(k)}: {inline(w[k])}' for k in ('id', 'name', 'category', 'runes', 'levelReq'))
        lines = [f'    {head},', f'    "stats": {inline(w["stats"])}']
        if w.get('rules'):
            lines[-1] += ','
            lines.append(f'    "rules": {inline(w["rules"])}')
        if w.get('triggers'):
            lines[-1] += ','
            lines.append('    "triggers": [\n' + ',\n'.join('      ' + inline(t) for t in w['triggers']) + '\n    ]')
        blocks.append('  {\n' + '\n'.join(lines) + '\n  }')
    write('runewords.json', '[\n' + ',\n'.join(blocks) + '\n]\n')


def write_relics(entries):
    blocks = []
    for r in entries:
        t = r['trigger']
        inner = ',\n'.join(f'      {json.dumps(k)}: {inline(v)}' for k, v in t.items())
        blocks.append(f'  {{\n    "id": {json.dumps(r["id"])},\n    "name": {json.dumps(r["name"], ensure_ascii=False)},\n    "trigger": {{\n{inner}\n    }}\n  }}')
    write('relics.json', '[\n' + ',\n'.join(blocks) + '\n]\n')


def main():
    write_indent('bases.json', merge(load('bases.json'), BASES), compact_size=('large_charm', 'grand_charm'))
    affixes = merge(load('affixes.json'), AFFIXES)
    for a in affixes:
        if a['id'] in AFFIX_WEIGHTS:
            a['weight'] = AFFIX_WEIGHTS[a['id']]
    write_indent('affixes.json', affixes)
    write_indent('items.json', merge(load('items.json'), UNIQUES + SET_ITEMS + CORRUPTED))
    write_indent('sets.json', SETS)
    write_runes(merge(load('runes.json'), RUNES))
    write_runewords(merge(load('runewords.json'), RUNEWORDS))
    write_relics(merge(load('relics.json'), RELICS))
    counts = {n: len(load(n)) for n in ('bases.json', 'affixes.json', 'items.json', 'sets.json', 'runes.json', 'runewords.json', 'relics.json')}
    print(counts)


if __name__ == '__main__':
    main()
