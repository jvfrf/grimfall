"""Writes data/skills/<class>.json for the five Phase 4 classes.

The trees are authored here in a compact form, because 150 skills are easier to
read, compare and tune side by side than in five long JSON files. The JSON files
are what the game loads; edit either, but re-running this overwrites them.

    python3 tools/skills/make_trees.py
"""
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')


def stats(id, name, tree, lvl, desc, per, req=None):
    s = {'id': id, 'name': name, 'tree': tree, 'levelReq': lvl, 'maxRank': 5}
    if req:
        s['requires'] = req
    s['description'] = desc
    s['statsPerRank'] = per
    return s


def trig(id, name, tree, lvl, desc, when, effect, text, per=None, req=None, syn=None, once=False):
    s = {'id': id, 'name': name, 'tree': tree, 'levelReq': lvl, 'maxRank': 5}
    if req:
        s['requires'] = req
    s['description'] = desc
    t = {'when': when, 'effect': effect}
    if once:
        t['once'] = True
    t['text'] = text
    if per:
        t['perRank'] = per
    s['trigger'] = t
    if syn:
        s['synergies'] = [{'from': f, 'percentPerRank': p} for f, p in syn]
    return s


# when
def hit(n): return {'on': 'hit', 'every': n}
def every(sec): return {'on': 'every', 'seconds': sec}
START = {'on': 'fightStart'}
CRIT = {'on': 'crit'}
BLOCK = {'on': 'block'}
DODGE = {'on': 'dodge'}
def below(pct): return {'on': 'belowHp', 'percent': pct}


# effects
def dmg(kind, amount, area=False, drain=None):
    e = {'do': 'damage', 'type': kind, 'amount': amount}
    if area:
        e['area'] = True
    if drain:
        e['drain'] = drain
    return e
def status(st, stacks, area=False):
    e = {'do': 'applyStatus', 'status': st, 'stacks': stacks}
    if area:
        e['area'] = True
    return e
def buff(stat, amount, sec): return {'do': 'buff', 'stat': stat, 'amount': amount, 'seconds': sec}
def curse(stat, amount, sec, area=False):
    e = {'do': 'curse', 'stat': stat, 'amount': amount, 'seconds': sec}
    if area:
        e['area'] = True
    return e
def heal(pct): return {'do': 'heal', 'percent': pct}
def barrier(pct): return {'do': 'barrier', 'percent': pct}


RES = lambda v: {'fireResist': v, 'coldResist': v, 'lightningResist': v, 'poisonResist': v}

CLASSES = {}

# ---------------------------------------------------------------- Huntress: bows and javelins, crits, poison, free hits from range
A, V, W = 'archery', 'venom', 'wilds'
CLASSES['huntress'] = ([
    (A, 'Archery', 'Bows, crits and range'),
    (V, 'Venom', 'Poisoned arrows and javelins'),
    (W, 'Wilds', 'Evasion, snares and the hunt'),
], [
    stats('precision', 'Precision', A, 1, 'Your shots find weak spots more often, and strike true.', {'critChance': 2, 'damageBonus': 4}),
    stats('quick_draw', 'Quick Draw', A, 1, 'Nock and loose faster.', {'attackSpeed': 0.05}),
    trig('multishot', 'Multishot', A, 3, 'Every few shots, a spread of arrows hits every enemy.', hit(4), dmg('physical', 10, area=True),
         'Every {every}th hit: {amount} damage to every enemy', {'amount': 4}, ['quick_draw'], [('quick_draw', 8)]),
    stats('keen_eye', 'Keen Eye', A, 3, 'Critical shots hit harder.', {'critMultiplier': 10}, ['precision']),
    stats('long_shot', 'Long Shot', A, 6, 'Shoot from further off: more free shots before melee foes reach you.', {'distance': 0.3, 'damageBonus': 2}, ['precision']),
    trig('strafe', 'Strafe', A, 6, 'Every few seconds, sweep the field with arrows.', every(6), dmg('physical', 12, area=True),
         'Every 6 seconds: {amount} damage to every enemy', {'amount': 4}, ['multishot'], [('multishot', 8)]),
    trig('piercing_arrow', 'Piercing Arrow', A, 6, 'Critical shots punch clean through.', CRIT, dmg('physical', 10),
         'On a critical hit: {amount} extra damage', {'amount': 4}, ['keen_eye'], [('precision', 6)]),
    trig('guided_arrow', 'Guided Arrow', A, 9, 'An arrow that never misses its mark.', hit(5), dmg('physical', 25),
         'Every {every}th hit: {amount} damage', {'amount': 8}, ['piercing_arrow'], [('keen_eye', 6), ('long_shot', 5)]),
    trig('deadeye', 'Deadeye', A, 9, 'Open the fight with lethal focus.', START, buff('critChance', 20, 8),
         'Fight start: +{amount}% critical chance for {seconds} seconds', {'amount': 4}, ['long_shot']),
    trig('arrow_storm', 'Arrow Storm', A, 9, 'Darken the sky with arrows.', every(10), dmg('physical', 30, area=True),
         'Every 10 seconds: {amount} damage to every enemy', {'amount': 10}, ['strafe'], [('strafe', 10), ('multishot', 5)]),

    stats('poison_tips', 'Poison Tips', V, 1, 'Your arrows and javelins carry venom.', {'poisonDamage': 2}),
    stats('toxic_coat', 'Toxic Coat', V, 1, 'Your Poison eats deeper.', {'poisonPower': 8}),
    trig('envenom', 'Envenom', V, 3, 'Every few hits drive the venom in.', hit(3), status('poison', 1),
         'Every {every}th hit: apply {stacks} Poison', {'stacks': 0.5}, ['poison_tips']),
    trig('plague_javelin', 'Plague Javelin', V, 3, 'Every few seconds, a javelin bursts into a poison cloud.', every(7), dmg('poison', 10, area=True),
         'Every 7 seconds: {amount} Poison damage to every enemy', {'amount': 4}, ['poison_tips'], [('poison_tips', 8)]),
    stats('lingering_venom', 'Lingering Venom', V, 6, 'Your Poison lasts in the blood; you shrug off theirs.', {'poisonPower': 10, 'poisonResist': 4}, ['toxic_coat']),
    trig('noxious_cloud', 'Noxious Cloud', V, 6, 'Open the fight in a choking cloud.', START, status('poison', 3, area=True),
         'Fight start: {stacks} Poison on every enemy', {'stacks': 1}, ['plague_javelin']),
    trig('weakening_toxin', 'Weakening Toxin', V, 6, 'Venom that softens flesh and armour.', hit(5), curse('armor', 15, 4),
         'Every {every}th hit: the target loses {amount} armour for {seconds} seconds', {'amount': 5}, ['envenom']),
    trig('blight', 'Blight', V, 9, 'Every few seconds, a cloud of rot rolls over the enemy.', every(9), dmg('poison', 25, area=True),
         'Every 9 seconds: {amount} Poison damage to every enemy', {'amount': 8}, ['noxious_cloud'], [('plague_javelin', 8), ('toxic_coat', 5)]),
    trig('rot', 'Rot', V, 9, 'Critical hits leave festering wounds.', CRIT, status('poison', 2),
         'On a critical hit: apply {stacks} Poison', {'stacks': 0.5}, ['lingering_venom']),
    stats('venom_mastery', 'Venom Mastery', V, 9, 'Master of every poison of the wild.', {'poisonDamage': 3, 'elementalBonus': 6}, ['weakening_toxin']),

    stats('evasion', 'Evasion', W, 1, 'Step out of the way.', {'dodgeChance': 2}),
    stats('hide_armor', 'Hide Armour', W, 1, 'Tough leathers and tougher skin.', {'maxHp': 12, 'armor': 3}),
    trig('fleet_foot', 'Fleet Foot', W, 3, 'Every dodge quickens your hands.', DODGE, buff('attackSpeed', 0.2, 3),
         'On a dodge: +{amount} attacks per second for {seconds} seconds', {'amount': 0.04}, ['evasion']),
    trig('snare_trap', 'Snare Trap', W, 3, 'The enemy blunders into your snares.', START, status('chill', 2, area=True),
         'Fight start: {stacks} Chill on every enemy', {'stacks': 0.5}, ['hide_armor']),
    trig('counter_shot', 'Counter Shot', W, 6, 'Answer every miss with an arrow.', DODGE, dmg('physical', 10),
         'On a dodge: {amount} damage', {'amount': 4}, ['fleet_foot'], [('evasion', 8)]),
    trig('hunters_mark', "Hunter's Mark", W, 6, 'Mark your prey: its guard falls.', START, curse('armor', 20, 12),
         'Fight start: the target loses {amount} armour for {seconds} seconds', {'amount': 5}, ['snare_trap']),
    stats('second_skin', 'Second Skin', W, 6, 'The wild has hardened you.', RES(5), ['hide_armor']),
    trig('wild_instinct', 'Wild Instinct', W, 9, 'Wounded, you are hard to pin down.', below(50), buff('dodgeChance', 15, 8),
         'Below 50% HP: +{amount}% dodge for {seconds} seconds', {'amount': 3}, ['counter_shot']),
    trig('mend_wounds', 'Mend Wounds', W, 9, 'Herbs and grit close your wounds.', every(8), heal(3),
         'Every 8 seconds: heal {percent}% of max HP', {'percent': 0.5}, ['second_skin'], [('hide_armor', 8)]),
    stats('predator', 'Predator', W, 9, 'The hunt makes you deadly.', {'damageBonus': 5, 'critChance': 1}, ['hunters_mark']),
])

# ---------------------------------------------------------------- Pyromancer: fire, cold and lightning spells, mana shields, burn stacking
F, C, S = 'fire', 'frost', 'storm'
CLASSES['pyromancer'] = ([
    (F, 'Fire', 'Burn stacking and explosions'),
    (C, 'Frost', 'Chill, ice and mana shields'),
    (S, 'Storm', 'Lightning bursts and critical strikes'),
], [
    stats('fire_bolt', 'Fire Bolt', F, 1, 'Your spells burn.', {'fireDamage': 4}),
    stats('kindling', 'Kindling', F, 1, 'Your Burns burn hotter.', {'burnPower': 10}),
    trig('fireball', 'Fireball', F, 3, 'Every few casts, a fireball bursts among the enemy.', hit(4), dmg('fire', 10, area=True),
         'Every {every}th hit: {amount} Fire damage to every enemy', {'amount': 4}, ['fire_bolt'], [('fire_bolt', 8)]),
    trig('immolate', 'Immolate', F, 3, 'Set the target alight.', hit(3), status('burn', 1),
         'Every {every}th hit: apply {stacks} Burn', {'stacks': 0.5}, ['kindling']),
    trig('inferno', 'Inferno', F, 6, 'Every few seconds, a gout of flame.', every(6), dmg('fire', 15, area=True),
         'Every 6 seconds: {amount} Fire damage to every enemy', {'amount': 5}, ['fireball'], [('fireball', 6), ('fire_bolt', 4)]),
    stats('fire_mastery', 'Fire Mastery', F, 6, 'Every spell burns brighter.', {'elementalBonus': 8}, ['fire_bolt']),
    trig('combust', 'Combust', F, 6, 'Critical spells explode.', CRIT, dmg('fire', 15),
         'On a critical hit: {amount} Fire damage', {'amount': 5}, ['immolate'], [('kindling', 6)]),
    trig('meteor', 'Meteor', F, 9, 'Call down a burning rock.', every(10), dmg('fire', 40, area=True),
         'Every 10 seconds: {amount} Fire damage to every enemy', {'amount': 12}, ['inferno'], [('inferno', 8), ('fireball', 5)]),
    trig('pyre', 'Pyre', F, 9, 'Open the fight blazing.', START, buff('elementalBonus', 30, 10),
         'Fight start: +{amount}% elemental damage for {seconds} seconds', {'amount': 6}, ['fire_mastery']),
    stats('hellfire', 'Hellfire', F, 9, 'Flames from below.', {'burnPower': 15, 'fireDamage': 2}, ['combust']),

    stats('ice_bolt', 'Ice Bolt', C, 1, 'Your spells chill.', {'coldDamage': 4.5}),
    stats('frost_armor', 'Frost Armour', C, 1, 'A shell of ice.', {'armor': 6, 'coldResist': 4}),
    trig('frost_nova', 'Frost Nova', C, 3, 'Every few seconds, a ring of frost slows every enemy.', every(6), status('chill', 2, area=True),
         'Every 6 seconds: {stacks} Chill on every enemy', {'stacks': 0.5}, ['ice_bolt']),
    trig('ice_blast', 'Ice Blast', C, 3, 'Every few casts, a shard of ice.', hit(4), dmg('cold', 12),
         'Every {every}th hit: {amount} Cold damage', {'amount': 4}, ['ice_bolt'], [('ice_bolt', 8)]),
    trig('mana_shield', 'Mana Shield', C, 3, 'Your mana takes the blows before your body does.', START, barrier(8),
         'Fight start: a barrier worth {percent}% of max HP', {'percent': 2}, ['frost_armor'], [('frost_armor', 5)]),
    trig('glacial_spike', 'Glacial Spike', C, 6, 'Freeze the target solid.', hit(6), status('stun', 1),
         'Every {every}th hit: Stun', {'every': -0.4}, ['ice_blast']),
    trig('ice_barrier', 'Ice Barrier', C, 6, 'Wounded, you wrap yourself in ice.', below(50), barrier(10),
         'Below 50% HP: a barrier worth {percent}% of max HP', {'percent': 2}, ['frost_armor']),
    stats('cold_mastery', 'Cold Mastery', C, 6, 'Bitter cold.', {'elementalBonus': 6, 'coldDamage': 1}, ['ice_bolt']),
    trig('blizzard', 'Blizzard', C, 9, 'A storm of ice.', every(9), dmg('cold', 30, area=True),
         'Every 9 seconds: {amount} Cold damage to every enemy', {'amount': 10}, ['glacial_spike'], [('ice_blast', 8), ('ice_bolt', 4)]),
    trig('arcane_ward', 'Arcane Ward', C, 9, 'Your mana shield renews itself.', every(12), barrier(6),
         'Every 12 seconds: a barrier worth {percent}% of max HP', {'percent': 1.5}, ['mana_shield'], [('mana_shield', 6)]),

    stats('charged_bolt', 'Charged Bolt', S, 1, 'Your spells crackle.', {'lightningDamage': 6}),
    stats('static', 'Static', S, 1, 'Sparks find the weak spot.', {'critChance': 2}),
    trig('chain_lightning', 'Chain Lightning', S, 3, 'Every few casts, lightning leaps from foe to foe.', hit(4), dmg('lightning', 10, area=True),
         'Every {every}th hit: {amount} Lightning damage to every enemy', {'amount': 4}, ['charged_bolt'], [('charged_bolt', 8)]),
    trig('telekinesis', 'Telekinesis', S, 3, 'Critical spells strike twice.', CRIT, dmg('lightning', 8),
         'On a critical hit: {amount} Lightning damage', {'amount': 3}, ['static']),
    trig('thunder_storm', 'Thunder Storm', S, 6, 'Bolts fall from a dark sky.', every(5), dmg('lightning', 18),
         'Every 5 seconds: {amount} Lightning damage', {'amount': 6}, ['chain_lightning'], [('chain_lightning', 6)]),
    stats('energy', 'Energy', S, 6, 'Critical spells hit harder.', {'critMultiplier': 10}, ['static']),
    trig('conductivity', 'Conductivity', S, 6, 'Charge the enemy: lightning bites deeper.', START, curse('lightningResist', 10, 15, area=True),
         'Fight start: every enemy loses {amount}% Lightning resistance for {seconds} seconds', {'amount': 4}, ['chain_lightning']),
    stats('lightning_mastery', 'Lightning Mastery', S, 9, 'Command the storm.', {'elementalBonus': 8, 'lightningDamage': 1}, ['energy']),
    trig('nova', 'Nova', S, 9, 'A ring of lightning bursts from you.', every(8), dmg('lightning', 28, area=True),
         'Every 8 seconds: {amount} Lightning damage to every enemy', {'amount': 9}, ['thunder_storm'], [('thunder_storm', 8), ('charged_bolt', 4)]),
    trig('storm_surge', 'Storm Surge', S, 9, 'Open the fight in a rush of power.', START, buff('attackSpeed', 0.4, 8),
         'Fight start: +{amount} attacks per second for {seconds} seconds', {'amount': 0.05}, ['telekinesis']),
])

# ---------------------------------------------------------------- Gravecaller: curses, bone spells, life drain, poison; no minions
B, K, P = 'bone', 'curses', 'plague'
CLASSES['gravecaller'] = ([
    (B, 'Bone', 'Bone spells and bone armour'),
    (K, 'Curses', 'Weaken, amplify and drain'),
    (P, 'Plague', 'Poison and rot'),
], [
    stats('bone_shards', 'Bone Shards', B, 1, 'Your wand flings splinters of bone.', {'minDamage': 2.5, 'maxDamage': 4}),
    trig('bone_armor', 'Bone Armour', B, 1, 'A cage of bone soaks the first blows.', START, barrier(8),
         'Fight start: a barrier worth {percent}% of max HP', {'percent': 2}),
    trig('bone_spear', 'Bone Spear', B, 3, 'Every few casts, a spear of bone.', hit(3), dmg('physical', 13),
         'Every {every}th hit: {amount} damage', {'amount': 5}, ['bone_shards'], [('bone_shards', 8)]),
    stats('bone_wall', 'Bone Wall', B, 3, 'Walls of bone between you and harm.', {'armor': 6, 'maxHp': 10}, ['bone_armor']),
    trig('teeth', 'Teeth', B, 6, 'Every few seconds, a spray of teeth.', every(5), dmg('physical', 12, area=True),
         'Every 5 seconds: {amount} damage to every enemy', {'amount': 4}, ['bone_spear'], [('bone_spear', 6)]),
    trig('bone_prison', 'Bone Prison', B, 6, 'Cage the target in bone.', hit(7), status('stun', 1),
         'Every {every}th hit: Stun', {'every': -0.5}, ['bone_wall']),
    stats('marrow', 'Marrow', B, 6, 'Splinters that find the heart.', {'critChance': 2, 'critMultiplier': 8}, ['bone_shards']),
    trig('bone_spirit', 'Bone Spirit', B, 9, 'A spirit of bone hunts the target.', every(8), dmg('physical', 35),
         'Every 8 seconds: {amount} damage', {'amount': 10}, ['teeth'], [('bone_spear', 6), ('teeth', 6)]),
    stats('bone_mastery', 'Bone Mastery', B, 9, 'Every bone spell hits harder.', {'damageBonus': 8}, ['marrow']),
    trig('ossuary', 'Ossuary', B, 9, 'Wounded, you vanish into a tomb of bone.', below(40), barrier(15),
         'Below 40% HP: a barrier worth {percent}% of max HP', {'percent': 3}, ['bone_prison'], [('bone_armor', 6)]),

    trig('amplify_damage', 'Amplify Damage', K, 1, 'Curse the target: its armour fails.', START, curse('armor', 20, 20),
         'Fight start: the target loses {amount} armour for {seconds} seconds', {'amount': 6}),
    trig('life_tap', 'Life Tap', K, 1, 'Every few casts, drink the target\'s life.', hit(2), dmg('physical', 11, drain=50),
         'Every {every}nd hit: {amount} damage, half of it healing you', {'amount': 3}),
    trig('weaken', 'Weaken', K, 3, 'Curse the target: its blows land softer.', START, curse('damageBonus', 15, 20),
         'Fight start: the target deals {amount}% less attack damage for {seconds} seconds', {'amount': 3}, ['amplify_damage']),
    stats('iron_maiden', 'Iron Maiden', K, 3, 'Those who strike you feel their own blows.', {'thorns': 2}, ['amplify_damage']),
    trig('decrepify', 'Decrepify', K, 6, 'Every few seconds, age the target.', every(10), curse('attackSpeed', 0.1, 5),
         'Every 10 seconds: the target attacks {amount} times per second slower for {seconds} seconds', {'amount': 0.03}, ['weaken']),
    trig('lower_resist', 'Lower Resist', K, 6, 'Strip the enemy\'s protection against poison.', START, curse('poisonResist', 15, 15, area=True),
         'Fight start: every enemy loses {amount}% Poison resistance for {seconds} seconds', {'amount': 4}, ['amplify_damage']),
    trig('dim_vision', 'Dim Vision', K, 6, 'Every few seconds, blind the enemy.', every(8), curse('critChance', 10, 5, area=True),
         'Every 8 seconds: every enemy loses {amount}% critical chance for {seconds} seconds', {'amount': 2}, ['weaken']),
    trig('terror', 'Terror', K, 9, 'Wounded, you send the enemy reeling.', below(50), status('stun', 1, area=True),
         'Below 50% HP: Stun every enemy', {'stacks': 0.5}, ['dim_vision']),
    stats('curse_mastery', 'Curse Mastery', K, 9, 'Your curses and poisons cut deeper.', {'elementalBonus': 5, 'poisonPower': 5}, ['lower_resist']),
    trig('soul_harvest', 'Soul Harvest', K, 9, 'Every few seconds, tear out a piece of the target\'s soul.', every(6), dmg('physical', 15, drain=60),
         'Every 6 seconds: {amount} damage, most of it healing you', {'amount': 5}, ['life_tap'], [('life_tap', 8)]),

    stats('corpse_venom', 'Corpse Venom', P, 1, 'Your wand drips grave poison.', {'poisonDamage': 2.5}),
    stats('deathly_air', 'Deathly Air', P, 1, 'Your Poison eats deeper.', {'poisonPower': 10}),
    trig('poison_explosion', 'Poison Explosion', P, 3, 'Every few casts, a burst of venom.', hit(4), dmg('poison', 9, area=True),
         'Every {every}th hit: {amount} Poison damage to every enemy', {'amount': 3}, ['corpse_venom'], [('corpse_venom', 8)]),
    trig('grave_rot', 'Grave Rot', P, 3, 'Rot spreads with every touch.', hit(3), status('poison', 1),
         'Every {every}th hit: apply {stacks} Poison', {'stacks': 0.5}, ['deathly_air']),
    trig('poison_nova', 'Poison Nova', P, 6, 'Every few seconds, a ring of poison.', every(7), dmg('poison', 16, area=True),
         'Every 7 seconds: {amount} Poison damage to every enemy', {'amount': 5}, ['poison_explosion'], [('poison_explosion', 8)]),
    stats('blood_pact', 'Blood Pact', P, 6, 'What you take, you keep.', {'lifeSteal': 2, 'maxHp': 8}, ['grave_rot']),
    trig('miasma', 'Miasma', P, 6, 'Open the fight in a cloud of plague.', START, status('poison', 3, area=True),
         'Fight start: {stacks} Poison on every enemy', {'stacks': 1}, ['deathly_air']),
    trig('corpse_explosion', 'Corpse Explosion', P, 9, 'The dead burst in a shower of rot.', every(10), dmg('poison', 35, area=True),
         'Every 10 seconds: {amount} Poison damage to every enemy', {'amount': 10}, ['poison_nova'], [('poison_nova', 8)]),
    stats('pestilence', 'Pestilence', P, 9, 'Plague without end.', {'poisonPower': 12}, ['miasma']),
    trig('leech', 'Leech', P, 9, 'Wounded, you drink deep.', below(50), heal(8),
         'Below 50% HP: heal {percent}% of max HP', {'percent': 2}, ['blood_pact']),
])

# ---------------------------------------------------------------- Templar: shields and block, auras, holy damage, thorns
D, U, R = 'devotion', 'bulwark', 'retribution'
CLASSES['templar'] = ([
    (D, 'Devotion', 'Holy damage and battle auras'),
    (U, 'Bulwark', 'Shields, block and faith'),
    (R, 'Retribution', 'Thorns and warding auras'),
], [
    stats('smite', 'Smite', D, 1, 'Your blows carry holy fire.', {'holyDamage': 2}),
    stats('might', 'Might', D, 1, 'An aura of strength.', {'damageBonus': 5}),
    trig('holy_bolt', 'Holy Bolt', D, 3, 'Every few blows, a bolt of light.', hit(3), dmg('holy', 9),
         'Every {every}th hit: {amount} Holy damage', {'amount': 3}, ['smite'], [('smite', 8)]),
    stats('zeal', 'Zeal', D, 3, 'Strike in a fury of faith.', {'attackSpeed': 0.05}, ['might']),
    trig('holy_fire', 'Holy Fire', D, 6, 'An aura that sears every enemy near you.', every(3), dmg('holy', 6, area=True),
         'Every 3 seconds: {amount} Holy damage to every enemy', {'amount': 2}, ['holy_bolt'], [('smite', 5)]),
    trig('blessed_hammer', 'Blessed Hammer', D, 6, 'Every few blows, a spinning hammer of light.', hit(5), dmg('holy', 14, area=True),
         'Every {every}th hit: {amount} Holy damage to every enemy', {'amount': 5}, ['holy_bolt'], [('holy_bolt', 6)]),
    trig('conviction', 'Conviction', D, 6, 'An aura that breaks the enemy\'s guard.', START, curse('armor', 15, 20, area=True),
         'Fight start: every enemy loses {amount} armour for {seconds} seconds', {'amount': 4}, ['might']),
    trig('fist_of_heavens', 'Fist of the Heavens', D, 9, 'Heaven strikes the target.', every(9), dmg('holy', 40),
         'Every 9 seconds: {amount} Holy damage', {'amount': 10}, ['blessed_hammer'], [('blessed_hammer', 6), ('holy_bolt', 5)]),
    trig('fanaticism', 'Fanaticism', D, 9, 'Open the fight in holy frenzy.', START, buff('attackSpeed', 0.25, 10),
         'Fight start: +{amount} attacks per second for {seconds} seconds', {'amount': 0.05}, ['zeal']),
    stats('sanctity', 'Sanctity', D, 9, 'Holy power fills you.', {'holyDamage': 2, 'damageBonus': 4}, ['holy_fire']),

    stats('shield_training', 'Shield Training', U, 1, 'Block more blows.', {'blockChance': 2}),
    stats('faith', 'Faith', U, 1, 'Faith keeps you standing.', {'maxHp': 15}),
    trig('shield_bash', 'Shield Bash', U, 3, 'Every block, smash back with the shield.', BLOCK, dmg('physical', 10),
         'On a block: {amount} damage', {'amount': 3}, ['shield_training'], [('shield_training', 8)]),
    stats('holy_shield', 'Holy Shield', U, 3, 'Your shield glows with light.', {'armor': 8, 'blockChance': 1}, ['shield_training']),
    stats('defiance', 'Defiance', U, 6, 'An aura of iron.', {'armor': 10}, ['faith']),
    trig('vengeance', 'Vengeance', U, 6, 'Every block calls down judgement.', BLOCK, dmg('holy', 12),
         'On a block: {amount} Holy damage', {'amount': 4}, ['shield_bash'], [('shield_bash', 6)]),
    trig('prayer', 'Prayer', U, 6, 'An aura of healing.', every(6), heal(2),
         'Every 6 seconds: heal {percent}% of max HP', {'percent': 0.5}, ['faith'], [('faith', 6)]),
    trig('sanctuary', 'Sanctuary', U, 9, 'Wounded, you are shielded by light.', below(50), barrier(15),
         'Below 50% HP: a barrier worth {percent}% of max HP', {'percent': 3}, ['holy_shield']),
    trig('aegis', 'Aegis', U, 9, 'Every block mends you.', BLOCK, heal(1.5),
         'On a block: heal {percent}% of max HP', {'percent': 0.3}, ['vengeance']),
    stats('salvation', 'Salvation', U, 9, 'An aura against the elements.', RES(5), ['defiance']),

    stats('thorns_aura', 'Thorns', R, 1, 'Those who strike you bleed for it.', {'thorns': 1.5}),
    stats('warding', 'Warding', R, 1, 'An aura against the elements.', RES(3)),
    stats('spiked_mail', 'Spiked Mail', R, 3, 'Armour bristling with spikes.', {'thorns': 1, 'armor': 4}, ['thorns_aura']),
    trig('cleansing', 'Cleansing', R, 3, 'Faith burns away poison, fire and wounds.', {'on': 'statusStacks', 'statuses': ['poison', 'burn', 'bleed'], 'stacks': 4},
         {'do': 'cleanse', 'statuses': ['poison', 'burn', 'bleed']}, 'At 4 stacks of Poison, Burn or Bleed: cleanse them', None, ['warding']),
    trig('penance', 'Penance', R, 6, 'Every block wounds every enemy.', BLOCK, dmg('physical', 8, area=True),
         'On a block: {amount} damage to every enemy', {'amount': 3}, ['spiked_mail'], [('thorns_aura', 8)]),
    trig('meditation', 'Meditation', R, 6, 'An aura of calm that closes wounds.', every(10), heal(3),
         'Every 10 seconds: heal {percent}% of max HP', {'percent': 0.6}, ['cleansing']),
    trig('redemption', 'Redemption', R, 6, 'Faith steadies you against stuns.', START, {'do': 'immune', 'status': 'stun', 'seconds': 6},
         'Fight start: immune to Stun for {seconds} seconds', {'seconds': 1}, ['warding']),
    trig('martyrdom', 'Martyrdom', R, 9, 'Wounded, every blow against you is punished.', below(40), buff('thorns', 15, 10),
         'Below 40% HP: +{amount} thorns for {seconds} seconds', {'amount': 4}, ['penance']),
    trig('hallowed_ground', 'Hallowed Ground', R, 9, 'An aura that burns the unholy.', every(4), dmg('holy', 5, area=True),
         'Every 4 seconds: {amount} Holy damage to every enemy', {'amount': 2}, ['meditation'], [('warding', 5)]),
    stats('unyielding', 'Unyielding', R, 9, 'You do not fall.', {'maxHp': 20, 'armor': 5}, ['redemption']),
])

# ---------------------------------------------------------------- Shadowblade: speed, dodge, traps, burst crits
X, H, T = 'assassination', 'shadows', 'traps'
CLASSES['shadowblade'] = ([
    (X, 'Assassination', 'Burst crits and finishing blows'),
    (H, 'Shadows', 'Dodge, speed and counters'),
    (T, 'Traps', 'Sentries and fire and lightning traps'),
], [
    stats('claw_mastery', 'Claw Mastery', X, 1, 'Strike where it kills.', {'critChance': 2}),
    stats('tiger_strike', 'Tiger Strike', X, 1, 'Heavier blows.', {'damageBonus': 5}),
    trig('dragon_claw', 'Dragon Claw', X, 3, 'Every critical hit, a second strike.', CRIT, dmg('physical', 8),
         'On a critical hit: {amount} extra damage', {'amount': 3}, ['claw_mastery'], [('claw_mastery', 8)]),
    trig('blade_fury', 'Blade Fury', X, 3, 'Every few strikes, a flurry of blades.', hit(4), dmg('physical', 10),
         'Every {every}th hit: {amount} damage', {'amount': 4}, ['tiger_strike']),
    trig('phoenix_strike', 'Phoenix Strike', X, 6, 'Every few strikes, a burst of flame.', hit(6), dmg('fire', 12, area=True),
         'Every {every}th hit: {amount} Fire damage to every enemy', {'amount': 4}, ['blade_fury'], [('tiger_strike', 6)]),
    stats('lethality', 'Lethality', X, 6, 'Critical hits hit harder.', {'critMultiplier': 12}, ['claw_mastery']),
    stats('venom', 'Venom', X, 6, 'Poisoned blades.', {'poisonDamage': 2}, ['dragon_claw']),
    trig('death_blossom', 'Death Blossom', X, 9, 'A whirl of blades through every enemy.', every(8), dmg('physical', 25, area=True),
         'Every 8 seconds: {amount} damage to every enemy', {'amount': 8}, ['phoenix_strike'], [('blade_fury', 6), ('phoenix_strike', 5)]),
    trig('ambush', 'Ambush', X, 9, 'Strike first, from the shadows.', START, buff('critChance', 30, 5),
         'Fight start: +{amount}% critical chance for {seconds} seconds', {'amount': 5}, ['lethality']),
    trig('shadow_strike', 'Shadow Strike', X, 9, 'Every few strikes, a poisoned blade in the dark.', hit(5), dmg('poison', 20),
         'Every {every}th hit: {amount} Poison damage', {'amount': 6}, ['venom'], [('venom', 8)]),

    stats('fade', 'Fade', H, 1, 'Hard to hit.', {'dodgeChance': 2}),
    stats('burst_of_speed', 'Burst of Speed', H, 1, 'Faster strikes.', {'attackSpeed': 0.05}),
    stats('weapon_block', 'Weapon Block', H, 3, 'Parry with your blades.', {'blockChance': 2}, ['fade']),
    trig('cloak_of_shadows', 'Cloak of Shadows', H, 3, 'Blind the enemy at the start.', START, curse('critChance', 10, 8, area=True),
         'Fight start: every enemy loses {amount}% critical chance for {seconds} seconds', {'amount': 3}, ['fade']),
    trig('mind_blast', 'Mind Blast', H, 6, 'Every few seconds, a blow to the mind.', every(9), status('stun', 1),
         'Every 9 seconds: Stun the target', {'stacks': 0.25}, ['cloak_of_shadows']),
    trig('riposte', 'Riposte', H, 6, 'Every dodge, strike back.', DODGE, dmg('physical', 10),
         'On a dodge: {amount} damage', {'amount': 4}, ['fade'], [('fade', 8)]),
    trig('quickness', 'Quickness', H, 6, 'Every dodge quickens you.', DODGE, buff('attackSpeed', 0.2, 3),
         'On a dodge: +{amount} attacks per second for {seconds} seconds', {'amount': 0.04}, ['burst_of_speed']),
    trig('shadow_master', 'Shadow Master', H, 9, 'Every dodge sets up a killing blow.', DODGE, buff('critChance', 25, 3),
         'On a dodge: +{amount}% critical chance for {seconds} seconds', {'amount': 5}, ['riposte']),
    trig('smoke_screen', 'Smoke Screen', H, 9, 'Wounded, you vanish into smoke.', below(50), buff('dodgeChance', 20, 6),
         'Below 50% HP: +{amount}% dodge for {seconds} seconds', {'amount': 3}, ['mind_blast']),
    stats('vanish', 'Vanish', H, 9, 'Faster than the eye.', {'dodgeChance': 2, 'attackSpeed': 0.04}, ['quickness']),

    trig('fire_blast', 'Fire Blast', T, 1, 'Every few seconds, a thrown bomb.', every(6), dmg('fire', 8, area=True),
         'Every 6 seconds: {amount} Fire damage to every enemy', {'amount': 3}),
    trig('shock_web', 'Shock Web', T, 1, 'Every few seconds, a web of sparks.', every(7), dmg('lightning', 8, area=True),
         'Every 7 seconds: {amount} Lightning damage to every enemy', {'amount': 3}),
    trig('charged_sentry', 'Charged Sentry', T, 3, 'A trap that spits bolts.', every(4), dmg('lightning', 9),
         'Every 4 seconds: {amount} Lightning damage', {'amount': 3}, ['shock_web'], [('shock_web', 6)]),
    trig('wake_of_fire', 'Wake of Fire', T, 3, 'A trap that spits flame.', every(5), dmg('fire', 10, area=True),
         'Every 5 seconds: {amount} Fire damage to every enemy', {'amount': 3}, ['fire_blast'], [('fire_blast', 6)]),
    stats('trap_mastery', 'Trap Mastery', T, 3, 'Better traps.', {'elementalBonus': 6}, ['fire_blast']),
    trig('lightning_sentry', 'Lightning Sentry', T, 6, 'A sentry that crackles with lightning.', every(3), dmg('lightning', 10),
         'Every 3 seconds: {amount} Lightning damage', {'amount': 3}, ['charged_sentry'], [('shock_web', 5), ('charged_sentry', 5)]),
    trig('inferno_sentry', 'Inferno Sentry', T, 6, 'A sentry that breathes fire.', every(6), dmg('fire', 14, area=True),
         'Every 6 seconds: {amount} Fire damage to every enemy', {'amount': 4}, ['wake_of_fire'], [('wake_of_fire', 6)]),
    trig('blade_sentinel', 'Blade Sentinel', T, 6, 'A spinning blade guards you.', every(4), dmg('physical', 9),
         'Every 4 seconds: {amount} damage', {'amount': 3}, ['trap_mastery']),
    trig('death_sentry', 'Death Sentry', T, 9, 'A sentry that blasts every enemy.', every(8), dmg('lightning', 30, area=True),
         'Every 8 seconds: {amount} Lightning damage to every enemy', {'amount': 9}, ['lightning_sentry'], [('lightning_sentry', 6)]),
    trig('wake_of_inferno', 'Wake of Inferno', T, 9, 'A river of fire.', every(9), dmg('fire', 30, area=True),
         'Every 9 seconds: {amount} Fire damage to every enemy', {'amount': 9}, ['inferno_sentry'], [('inferno_sentry', 6), ('fire_blast', 4)]),
])


for cls, (trees, skills) in CLASSES.items():
    ids = [s['id'] for s in skills]
    assert len(ids) == len(set(ids)) == 30, (cls, len(ids))
    by = {s['id']: s for s in skills}
    for s in skills:
        for r in s.get('requires', []):
            assert r in by and by[r]['levelReq'] <= s['levelReq'], (cls, s['id'], r)
        for syn in s.get('synergies', []):
            assert syn['from'] in by, (cls, s['id'], syn)
    for t, *_ in trees:
        assert sum(1 for s in skills if s['tree'] == t) == 10, (cls, t)
    out = {'classId': cls, 'trees': [{'id': t, 'name': n, 'theme': th} for t, n, th in trees], 'skills': skills}
    with open(os.path.join(ROOT, 'data', 'skills', f'{cls}.json'), 'w') as f:
        f.write(json.dumps(out, indent=2, ensure_ascii=False) + '\n')
    print(cls, len(skills))
