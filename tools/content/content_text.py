"""
Trigger builders for the content scripts, and the tooltip text made from a trigger.

    trigger(crit(), dmg('fire', 12))  ->  {'when': {'on': 'crit'}, 'effect': {...}, 'text': 'On crit: deal 12 Fire damage'}

`roll_trigger` is the affix form: its number rolls between `roll`, and the text holds {value}.
"""

# ---------------------------------------------------------------- when

def every(seconds, after=None):
    w = {'on': 'every', 'seconds': seconds}
    if after is not None:
        w['after'] = after
    return w


def hit(n=1):
    return {'on': 'hit', 'every': n}


def crit():
    return {'on': 'crit'}


def block():
    return {'on': 'block'}


def dodge():
    return {'on': 'dodge'}


def start():
    return {'on': 'fightStart'}


def below(percent):
    return {'on': 'belowHp', 'percent': percent}


def stacks(statuses, n):
    return {'on': 'statusStacks', 'statuses': statuses, 'stacks': n}


def applied(status_):
    return {'on': 'statusApplied', 'status': status_}


# ---------------------------------------------------------------- what

def dmg(type_, amount, area=False, drain=None):
    e = {'do': 'damage', 'type': type_, 'amount': amount}
    if area:
        e['area'] = True
    if drain:
        e['drain'] = drain
    return e


def status(status_, n, area=False):
    e = {'do': 'applyStatus', 'status': status_, 'stacks': n}
    if area:
        e['area'] = True
    return e


def heal(percent):
    return {'do': 'heal', 'percent': percent}


def buff(stat, amount, seconds):
    return {'do': 'buff', 'stat': stat, 'amount': amount, 'seconds': seconds}


def curse(stat, amount, seconds, area=False):
    e = {'do': 'curse', 'stat': stat, 'amount': amount, 'seconds': seconds}
    if area:
        e['area'] = True
    return e


def barrier(percent):
    return {'do': 'barrier', 'percent': percent}


def cleanse(statuses):
    return {'do': 'cleanse', 'statuses': statuses}


def immune(status_, seconds):
    return {'do': 'immune', 'status': status_, 'seconds': seconds}


# ---------------------------------------------------------------- text

STATUS = {'bleed': 'Bleed', 'burn': 'Burn', 'poison': 'Poison', 'chill': 'Chill', 'stun': 'Stun'}
GOT = {'bleed': 'When bleeding', 'burn': 'When set on fire', 'poison': 'When poisoned', 'chill': 'When chilled', 'stun': 'When stunned'}
DAMAGE = {'physical': '', 'fire': 'Fire ', 'cold': 'Cold ', 'lightning': 'Lightning ', 'poison': 'Poison ', 'holy': 'Holy '}
# How a buffed or cursed stat reads after its number.
STAT = {
    'attackSpeed': ' attacks per second', 'damageBonus': '% damage', 'armor': ' armor', 'critChance': '% crit chance',
    'critMultiplier': '% crit damage', 'dodgeChance': '% dodge chance', 'blockChance': '% block chance', 'lifeSteal': '% life steal',
    'elementalBonus': '% elemental damage', 'damageTaken': '% damage taken', 'fireResist': '% fire resist', 'coldResist': '% cold resist',
    'lightningResist': '% lightning resist', 'poisonResist': '% poison resist', 'thorns': ' thorns',
}


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def num(v):
    return str(int(v)) if float(v).is_integer() else str(v)


def when_text(w):
    on = w['on']
    if on == 'fightStart':
        return 'At the start of the fight'
    if on == 'every':
        s = f"Every {num(w['seconds'])} seconds"
        return s + (f" after {num(w['after'])} seconds" if 'after' in w else '')
    if on == 'hit':
        return 'On hit' if w['every'] == 1 else f"Every {ordinal(w['every'])} hit"
    if on in ('crit', 'block', 'dodge'):
        return f'On {on}'
    if on == 'belowHp':
        return f"Below {w['percent']}% HP"
    if on == 'statusStacks':
        return f"At {w['stacks']} {' or '.join(STATUS[s] for s in w['statuses'])} stacks"
    if on == 'statusApplied':
        return GOT[w['status']]
    raise ValueError(on)


def effect_text(e, value=None):
    v = (lambda x: '{value}') if value else num
    d = e['do']
    if d == 'damage':
        t = f"deal {v(e['amount'])} {DAMAGE[e['type']]}damage"
        if e.get('area'):
            t += ' to every enemy'
        if e.get('drain'):
            t += f", healing {e['drain']}% of it"
        return t
    if d == 'applyStatus':
        return f"apply {v(e['stacks'])} {STATUS[e['status']]}" + (' to every enemy' if e.get('area') else '')
    if d == 'heal':
        return f"heal {v(e['percent'])}% of max HP"
    if d == 'buff':
        return f"+{v(e['amount'])}{STAT[e['stat']]} for {num(e['seconds'])} seconds"
    if d == 'curse':
        who = 'every enemy loses' if e.get('area') else 'the enemy loses'
        return f"{who} {v(e['amount'])}{STAT[e['stat']]} for {num(e['seconds'])} seconds"
    if d == 'barrier':
        return f"a barrier of {v(e['percent'])}% of max HP"
    if d == 'cleanse':
        return f"clear all {' and '.join(STATUS[s] for s in e['statuses'])}"
    if d == 'immune':
        return f"{num(e['seconds'])} seconds of {STATUS[e['status']]} immunity"
    raise ValueError(d)


def trigger(when, effect, once=False):
    t = {'when': when, 'effect': effect, 'text': f'{when_text(when)}: {effect_text(effect)}'}
    if once:
        t['once'] = True
    return t


def roll_trigger(when, effect, roll):
    """An affix's trigger: the number rolls between `roll` (the effect holds the low end until rolled)."""
    key = {'damage': 'amount', 'applyStatus': 'stacks', 'heal': 'percent', 'buff': 'amount', 'curse': 'amount', 'barrier': 'percent'}[effect['do']]
    effect = {**effect, key: roll[0]}
    return {'when': when, 'effect': effect, 'text': f'{when_text(when)}: {effect_text(effect, value=True)}', 'roll': roll}
