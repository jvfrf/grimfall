/**
 * The fight arena: replays a fight's event log on an isometric floor. Fighters with a
 * pre-rendered sprite sheet (src/sprites) are drawn with it; the rest are placeholder shapes. Used by the game's fight screen and by the dev fight viewer.
 * Internal resolution is 640×360 (from the art bible), scaled up with crisp pixels.
 *
 * Side 0 is always one player build; side 1 can be a build, a monster, a boss
 * (which may summon more units mid-fight) or a pack.
 */
import { MONSTERS, computeStats, monsterBuild, type Build, type DamageType, type FightResult, type SimEvent, type Team } from '@grimfall/core';
import { AnimatedSprite, Application, Container, Graphics, Sprite, Text } from 'pixi.js';
import { heroSheets, weaponLook } from './looks';
import { buildLayered, layeredLook, layeredSheet, skinIsLayered } from './layered';
import { play as playSound, swingCue } from './audio';
import { loadSkin, loadSprites, skinIsLoaded, type Art, type Facing, type SpriteSheet } from './sprites';
import { dyeFilter } from './cosmetics';

export const ARENA_WIDTH = 640;
export const ARENA_HEIGHT = 360;

const DAMAGE_COLORS: Record<DamageType, number> = {
  physical: 0xe9dfc9,
  fire: 0xe0702a,
  holy: 0xf2d675,
  cold: 0x6cb4e6,
  lightning: 0xe6d84a,
  poison: 0x6fbf4a,
};
const GOLD = 0xc9a24a;
const HEAL = 0x5fd16a;
const FLOAT_MS = 900;

/** Where each unit on the right side stands. The first is the main opponent; packs and summons fill in around it. */
const RIGHT_SPOTS = [
  { x: 410, y: 196 },
  { x: 468, y: 226 },
  { x: 352, y: 168 },
  { x: 478, y: 172 },
  { x: 360, y: 226 },
  { x: 520, y: 202 },
];
const LEFT_SPOT = { x: 230, y: 262 };

/** Floor colors per zone stage. */
export const FLOOR_TINTS = {
  default: { floor: 0x1f1a15, edge: 0x3a2f25 },
  outer: { floor: 0x1c1d14, edge: 0x353a24 },
  depths: { floor: 0x15181c, edge: 0x28303a },
  throne: { floor: 0x1f1414, edge: 0x4a2a22 },
} as const;
export type FloorTint = keyof typeof FLOOR_TINTS;

interface UnitView {
  root: Container;
  home: { x: number; y: number };
  facing: { x: number; y: number };
  lunge: number;
  dying: boolean;
  bar: Graphics;
  maxHp: number;
  scale: number;
  sprite?: UnitSprite;
  /** Height of the figure above its feet (health bar and floating numbers go above it). */
  height: number;
  /** A ranged fighter's projectile colour; melee fighters have none. */
  bolt?: number;
  /** What's left of a mana shield or bone armour, drawn as a faint ward while it lasts. */
  barrier: number;
  ward: Graphics;
}

/** A projectile in flight: launched so that it lands exactly when its hit does. */
interface Shot {
  t: number;
  side: 0 | 1;
  unit: number;
  target: 0 | 1;
  targetUnit: number;
  g?: Graphics;
  done: boolean;
}

/** How long a projectile flies, in fight time. */
const SHOT_MS = 220;
const BARRIER_BLUE = 0x7fb0ff;
const CURSE_PURPLE = 0xb07ad8;

/** A ranged fighter's projectile colour, from its class and the element it leans on. */
function boltColor(build: Build): number | undefined {
  const st = computeStats(build);
  if (st.distance <= 0) return undefined;
  if (build.classId === 'huntress') return 0xe6dcc0;
  if (build.classId === 'gravecaller') return 0xc8e0a8;
  const best = (['fireDamage', 'coldDamage', 'lightningDamage', 'poisonDamage'] as const).reduce((a, b) => (st[b] > st[a] ? b : a));
  if (st[best] <= 0) return 0xd8cbb0;
  return { fireDamage: 0xe0702a, coldDamage: 0x8fc8ff, lightningDamage: 0xf5e66b, poisonDamage: 0x8fd060 }[best];
}

type SpriteAnim = 'idle' | 'attack' | 'hit' | 'death';

/** A fighter drawn from a sprite sheet: idle on a loop, the attack once per swing, a flinch when hit,
 * and a death that ends as a corpse on the floor. */
interface UnitSprite {
  anim: AnimatedSprite;
  sheet: SpriteSheet;
  facing: Facing;
  current: SpriteAnim;
  /** A shield drawn over the body, frame for frame (its sheet cuts it out where the body is in front). */
  layer?: { sprite: Sprite; sheet: SpriteSheet };
}

/** Side bars at the top of the screen: name and total HP for each side. */
interface SideBar {
  name: Text;
  fill: Graphics;
  text: Text;
  x: number;
  maxHp: number;
}

interface Floater {
  text: Text;
  life: number;
}

export interface PlayOptions {
  /** Overrides the names shown at the top (for example "Pretender: Bleed Reaver"). */
  names?: [string, string];
  floor?: FloorTint;
  /** The zone the fight is in: its own backdrop, if it has one, replaces the stage's. */
  zone?: string;
}

export interface ArenaOptions {
  /** Draw each side's name and HP bar at the top. The game draws its own (life orb, boss bar). */
  bars?: boolean;
}

const seconds = (ms: number): string => `${(ms / 1000).toFixed(1)}s`;

export class Arena {
  /** Called for each combat log line. */
  onLog: (text: string, cls: string) => void = () => {};
  /** Called once when the replay reaches the end (or is skipped). */
  onFinish: (result: FightResult) => void = () => {};
  /** Called whenever a side's total HP changes, for HUDs drawn outside the canvas. */
  onHp: (side: 0 | 1, hp: number, maxHp: number) => void = () => {};
  /** Playback speed multiplier. */
  speed = 1;

  private readonly floor = new Graphics();
  private readonly backdrop = new Sprite();
  private glow: Graphics | null = null;
  private readonly unitLayer = new Container();
  private readonly overlay = new Container();
  private readonly sideBars: [SideBar, SideBar];
  private readonly floaters: Floater[] = [];
  private views: [UnitView[], UnitView[]] = [[], []];
  private result: FightResult | null = null;
  private names: [string, string] = ['', ''];
  private rightList: Build[] = [];
  private leftBuild: Build | null = null;
  /** The hero's "low life" line is said once a fight. */
  private lowLifeSaid = false;
  private shots: Shot[] = [];
  private summonedBuilds = new Map<number, Build>();
  private cursor = 0;
  private playMs = 0;
  /** Attack events in order, so swings can start early enough for the blow to land on the hit. */
  private swings: { t: number; side: 0 | 1; unit: number; started: boolean }[] = [];
  private swingCursor = 0;
  private finished = true;

  private constructor(
    readonly app: Application,
    options: ArenaOptions,
    private readonly art: Art,
  ) {
    const arena = new Container();
    app.stage.addChild(arena);
    const glow = new Graphics().ellipse(320, 230, 200, 70).fill({ color: 0xc9a24a, alpha: 0.05 });
    this.glow = glow;
    arena.addChild(this.backdrop, this.floor, glow, this.unitLayer);
    app.stage.addChild(this.overlay);
    this.drawFloor('default');
    this.sideBars = [this.makeSideBar(0), this.makeSideBar(1)];
    this.overlay.children.forEach((c) => (c.visible = options.bars !== false));
    app.ticker.add((ticker) => this.tick(ticker.deltaMS));
  }

  static async create(host: HTMLElement, options: ArenaOptions = {}): Promise<Arena> {
    const app = new Application();
    await app.init({ width: ARENA_WIDTH, height: ARENA_HEIGHT, background: 0x0d0b0a, antialias: false, resolution: 1 });
    host.append(app.canvas);
    return new Arena(app, options, await loadSprites());
  }

  get canvas(): HTMLCanvasElement {
    return this.app.canvas;
  }

  get isFinished(): boolean {
    return this.finished;
  }

  /** Starts replaying a fight. `left` and `right` must be the fighters the result was simulated with. */
  play(result: FightResult, left: Build, right: Team, options: PlayOptions = {}): void {
    // A skin's sheets load the first time someone wears it; the fight starts once they're in.
    const skins = [...new Set([left, ...(Array.isArray(right) ? right : [right])].flatMap((b) => (b.skin ? [b.skin] : [])))];
    const missing = skins.filter((k) => !skinIsLoaded(k) && !skinIsLayered(k));
    // Layered heroes (D2-style pieces) are stacked the first time a set of gear is seen; the fight starts once they're in.
    const looks = [left, ...(Array.isArray(right) ? right : [right])].flatMap((b) => {
      const look = this.layered(b);
      return look && !layeredSheet(look.key) ? [look] : [];
    });
    if (missing.length || looks.length) {
      this.finished = false;
      void Promise.all([...missing.map((k) => loadSkin(this.art, k)), ...looks.map((l) => buildLayered(l))]).then(() => this.play(result, left, right, options));
      return;
    }
    this.result = result;
    this.names = options.names ?? [result.summary[0].name, result.summary[1].name];
    this.rightList = Array.isArray(right) ? right : [right];
    this.leftBuild = left;
    this.lowLifeSaid = false;
    for (const shot of this.shots) shot.g?.destroy();
    this.shots = [];
    this.cursor = 0;
    this.playMs = 0;
    this.finished = false;
    this.swings = result.events.filter((e) => e.kind === 'attack').map((e) => ({ t: e.t, side: e.side, unit: e.unit ?? 0, started: false }));
    this.shots = result.events
      .filter((e) => e.kind === 'attack' && e.target !== undefined)
      .map((e) => ({ t: e.t, side: e.side, unit: e.unit ?? 0, target: e.target!, targetUnit: e.targetUnit ?? 0, done: false }));
    this.swingCursor = 0;
    this.drawFloor(options.floor ?? 'default', options.zone);
    for (const f of this.floaters.splice(0)) f.text.destroy();
    this.unitLayer.removeChildren().forEach((c) => c.destroy());

    this.summonedBuilds = new Map();
    const first = result.events[0];
    this.views = [
      [this.makeUnit(0, 0, left, result.summary[0].maxHp)],
      this.rightList.map((b, i) => this.makeUnit(1, i, b, first?.unitHp[1][i] ?? 1)),
    ];
    // Summons appear later; remember their builds by unit index for sizing and names.
    for (const e of result.events) {
      if (e.kind === 'summon' && e.unit !== undefined) {
        const m = Object.values(MONSTERS).find((x) => x.name === e.label);
        if (m) this.summonedBuilds.set(e.unit, monsterBuild(m.id));
      }
    }
    const [a, b] = this.sideBars;
    a.name.text = this.names[0];
    b.name.text = this.names[1];
    a.maxHp = result.summary[0].maxHp;
    b.maxHp = this.rightList.reduce((sum, _b, i) => sum + (first?.unitHp[1][i] ?? 0), 0) || result.summary[1].maxHp;
    this.setSideHp(0, a.maxHp);
    this.setSideHp(1, b.maxHp);
    for (const side of [0, 1] as const) this.views[side].forEach((v) => this.setUnitHp(v, v.maxHp));
    this.app.ticker.start();
  }

  /** Jumps to the end of the fight. */
  skip(): void {
    const result = this.result;
    if (!result || this.finished) return;
    while (this.cursor < result.events.length) {
      const e = result.events[this.cursor++];
      if (e) this.playEvent(e, true);
    }
    this.playMs = result.durationMs;
    this.finish();
  }

  /** Pauses rendering while the arena is hidden. */
  pause(): void {
    this.app.ticker.stop();
  }

  // ---------- drawing ----------

  private drawFloor(tint: FloorTint, zone?: string): void {
    // A rendered backdrop (the zone's own, else the stage's) replaces the drawn floor.
    const art = (zone ? this.art.backdrops.get(zone) : undefined) ?? this.art.backdrops.get(tint);
    this.backdrop.texture = art ?? this.backdrop.texture;
    this.backdrop.visible = !!art;
    this.floor.visible = !art;
    if (this.glow) this.glow.visible = !art;
    const colors = FLOOR_TINTS[tint];
    this.floor.clear().poly([320, 140, 560, 230, 320, 320, 80, 230]).fill(colors.floor).stroke({ color: colors.edge, width: 2 });
  }

  private makeSideBar(side: 0 | 1): SideBar {
    const x = side === 0 ? 16 : ARENA_WIDTH - 216;
    const name = new Text({ text: '', style: { fontFamily: 'Cinzel', fontSize: 12, fill: 0xe9dfc9, fontWeight: '700' } });
    name.position.set(x, 8);
    const back = new Graphics().rect(x, 26, 200, 10).fill(0x2b0f10).stroke({ color: 0x3a2f25, width: 1 });
    const fill = new Graphics();
    const text = new Text({ text: '', style: { fontFamily: 'Alegreya Sans', fontSize: 11, fill: 0xbfb29a } });
    text.position.set(x, 38);
    this.overlay.addChild(name, back, fill, text);
    return { name, fill, text, x, maxHp: 1 };
  }

  private setSideHp(side: 0 | 1, hp: number): void {
    const bar = this.sideBars[side];
    const width = Math.max(0, Math.min(1, hp / bar.maxHp)) * 200;
    bar.fill.clear().rect(bar.x, 26, width, 10).fill(0xa3282b);
    bar.text.text = `${Math.max(0, Math.round(hp))} / ${Math.round(bar.maxHp)}`;
    this.onHp(side, Math.max(0, hp), bar.maxHp);
  }

  private makeUnit(side: 0 | 1, unit: number, build: Build | undefined, maxHp: number): UnitView {
    const home = side === 0 ? LEFT_SPOT : RIGHT_SPOTS[unit % RIGHT_SPOTS.length]!;
    const facing = side === 0 ? { x: 1, y: -0.4 } : { x: -1, y: 0.4 };
    const kind = build ? MONSTERS[monsterId(build)]?.kind : undefined;
    const isBoss = kind === 'boss' || kind === 'elite';
    // Sprites carry their own size; the placeholder shapes are scaled to tell bosses and packs apart.
    const scale = build && this.sheetFor(build) ? 1 : side === 0 ? 1 : isBoss ? 1.3 : unit === 0 && !kind ? 1 : 0.8;
    const color = side === 0 ? 0x9a7a52 : isBoss ? 0x5a2a4a : kind ? 0x7a3a3a : 0x5a5f7a;
    const root = new Container();
    root.position.set(home.x, home.y);
    root.scale.set(scale);
    const sized = build ? this.sheetFor(build) : undefined;
    const height = sized ? sized.top : 60;
    const shadowW = sized ? Math.max(16, Math.min(40, sized.top * 0.32)) : 18;
    const shadow = new Graphics().ellipse(0, 0, shadowW, shadowW * 0.4).fill({ color: 0x000000, alpha: 0.5 });
    // A champion's or unique's modifier glows under its feet, the way D2 marks them.
    if (build?.aura) {
      const c = parseInt(build.aura.slice(1), 16);
      shadow
        .ellipse(0, 0, shadowW * 1.9, shadowW * 0.8).fill({ color: c, alpha: 0.12 })
        .ellipse(0, 0, shadowW * 1.4, shadowW * 0.58).fill({ color: c, alpha: 0.18 })
        .ellipse(0, 0, shadowW * 1.05, shadowW * 0.42).stroke({ color: c, alpha: 0.55, width: 1.5 });
    }
    const body = new Graphics()
      .rect(-10, -44, 20, 40)
      .fill(color)
      .rect(2, -44, 8, 40)
      .fill({ color: 0x000000, alpha: 0.25 })
      .circle(0, -52, 8)
      .fill(color);
    const bar = new Graphics();
    const sheet = build ? this.sheetFor(build) : undefined;
    let sprite: UnitSprite | undefined;
    if (sheet) {
      const look: Facing = side === 0 ? 'ur' : 'dl';
      const anim = new AnimatedSprite(sheet.frames.get(`${look}:idle`) ?? []);
      anim.anchor.set(sheet.anchor.x, sheet.anchor.y);
      anim.animationSpeed = (sheet.fps.idle ?? 6) / 60;
      // Units on the same side start their idle out of step.
      anim.gotoAndPlay(unit % anim.totalFrames);
      sprite = { anim, sheet, facing: look, current: 'idle' };
      // an armour dye (Ash shop): a colour filter over the figure (and its shield), never its shadow or bar
      const dye = build && !monsterId(build) ? dyeFilter(build.dye) : null;
      if (dye) anim.filters = dye;
      const layerSheet = build && this.layerFor(build, sheet);
      if (layerSheet) {
        const over = new Sprite();
        over.anchor.set(sheet.anchor.x, sheet.anchor.y);
        sprite.layer = { sprite: over, sheet: layerSheet };
        if (dye) over.filters = dyeFilter(build.dye);
        const s = sprite;
        anim.onFrameChange = () => this.syncLayer(s);
        this.syncLayer(s);
        root.addChild(shadow, anim, over, bar);
      } else {
        root.addChild(shadow, anim, bar);
      }
    } else {
      root.addChild(shadow, body, bar);
    }
    this.unitLayer.addChild(root);
    // Draw back-to-front so nearer units overlap farther ones.
    this.unitLayer.children.sort((a, b) => a.y - b.y);
    // a mana shield or bone armour: a faint ward over the figure while it holds
    const ward = new Graphics()
      .ellipse(0, -height * 0.5, Math.max(18, height * 0.42), height * 0.62)
      .fill({ color: BARRIER_BLUE, alpha: 0.1 })
      .stroke({ color: BARRIER_BLUE, alpha: 0.55, width: 1.5 });
    ward.visible = false;
    root.addChild(ward);
    const bolt = build ? boltColor(build) : undefined;
    return { root, home, facing, lunge: 0, dying: false, bar, maxHp, scale, sprite, height, bolt, barrier: 0, ward };
  }

  /** The fighter behind an event: the hero, an opponent, or a unit summoned mid-fight. */
  private buildOf(side: 0 | 1, unit: number | undefined): Build | undefined {
    if (side === 0) return this.leftBuild ?? undefined;
    return this.rightList[unit ?? 0] ?? this.summonedBuilds.get(unit ?? -1);
  }

  /** The sounds of one fight event (data/audio.json): weapons, impacts, statuses, cries and voices. */
  private sound(e: SimEvent): void {
    const actor = this.buildOf(e.side, e.unit);
    const target = e.target !== undefined ? this.buildOf(e.target, e.targetUnit) : undefined;
    const monster = (b: Build | undefined) => (b ? monsterId(b) : undefined);
    switch (e.kind) {
      case 'attack':
        if (!actor) return;
        playSound(swingCue({ ...actor, monsterId: monster(actor) }, weaponLook(actor.items)));
        if (monster(actor)) playSound(`monster.${monster(actor)}.attack`);
        else playSound(`voice.${actor.classId}.attack`);
        return;
      case 'hit': {
        playSound(`hit.${e.damageType ?? 'physical'}`);
        if (e.crit) playSound('hit.crit');
        if (!target || e.target === undefined) return;
        if (monster(target)) {
          playSound(`monster.${monster(target)}.hurt`);
          return;
        }
        const max = this.result?.summary[e.target].maxHp ?? 1;
        const hp = e.hp[e.target];
        if (e.target === 0 && !this.lowLifeSaid && hp > 0 && hp < max * 0.25) {
          this.lowLifeSaid = true;
          playSound(`voice.${target.classId}.low_life`);
        } else if ((e.amount ?? 0) > max * 0.08) playSound(`voice.${target.classId}.hurt`);
        return;
      }
      case 'dot':
        if (e.status) playSound(`dot.${e.status}`);
        return;
      case 'status':
        if (e.status === 'stun' || e.status === 'chill') playSound(`status.${e.status}`);
        return;
      case 'suddenDeath':
        playSound('sudden_death');
        return;
      case 'summon':
        playSound('summon');
        this.bossLine('phase');
        return;
      case 'barrier':
      case 'heal':
        playSound(e.kind);
        // a boss's own ward or heal mid-fight is a new phase
        if (e.side === 1 && e.t > 0) this.bossLine('phase');
        return;
      case 'death':
        if (monster(actor)) {
          playSound(`monster.${monster(actor)}.death`);
          if (this.isBoss(actor)) playSound(`voice.boss.${monster(actor)}.death`, { always: true });
        } else {
          playSound('death.hero');
          if (actor) playSound(`voice.${actor.classId}.death`, { always: true });
        }
        return;
      case 'dodge':
      case 'block':
      case 'absorb':
      case 'curse':
      case 'immune':
      case 'relic':
      case 'cancel':
        playSound(e.kind);
        return;
      default:
        return;
    }
  }

  private isBoss(b: Build | undefined): boolean {
    const id = b ? monsterId(b) : undefined;
    const kind = id ? MONSTERS[id]?.kind : undefined;
    return kind === 'boss' || kind === 'elite';
  }

  /** A boss's spoken line (intro, phase, death), when the opponent is a boss. */
  bossLine(which: 'intro' | 'phase' | 'death'): void {
    const boss = this.rightList.find((b) => this.isBoss(b));
    const id = boss ? monsterId(boss) : undefined;
    if (id) playSound(`voice.boss.${id}.${which}`, { always: which !== 'phase' });
  }

  /** The pieces a hero is stacked from, when their class has layered art (in their skin's look, if it has pieces). */
  private layered(build: Build): ReturnType<typeof layeredLook> {
    if (monsterId(build)) return undefined;
    if (build.skin && !skinIsLayered(build.skin)) return undefined;   // a skin with only whole sheets keeps them
    return layeredLook(build.classId, build.items, false, build.skin);
  }

  /** The sprite sheet for a fighter: a monster's own, a hero stacked from the pieces of what they wear, or (a class
   * without layered art yet) its class in the tier of its body armour. */
  private sheetFor(build: Build): SpriteSheet | undefined {
    const monster = monsterId(build);
    if (monster) return this.art.sheets.get(monster);
    const look = this.layered(build);
    const stacked = look && layeredSheet(look.key);
    if (stacked) return stacked;
    for (const name of heroSheets(build.classId, build.items, '', build.skin).body) {
      const sheet = this.art.sheets.get(name);
      if (sheet) return sheet;
    }
    return undefined;
  }

  /** The shield layer for a hero, if the class has art for the shield they carry with this body. */
  private layerFor(build: Build, body: SpriteSheet): SpriteSheet | undefined {
    if (monsterId(build)) return undefined;
    const look = this.layered(build);
    if (look && layeredSheet(look.key) === body) return undefined; // the off hand is one of its pieces
    const name = heroSheets(build.classId, build.items).shield;
    const sheet = name ? this.art.sheets.get(name) : undefined;
    // the layer was drawn for the one-handed body: same cell, same frame counts
    return sheet && sheet.cell === body.cell ? sheet : undefined;
  }

  /** Shows the shield frame that matches the body's current frame. */
  private syncLayer(s: UnitSprite): void {
    if (!s.layer) return;
    const frames = s.layer.sheet.frames.get(`${s.facing}:${s.current}`);
    const tex = frames?.[s.anim.currentFrame];
    s.layer.sprite.visible = !!tex;
    if (tex) s.layer.sprite.texture = tex;
  }

  private setUnitHp(view: UnitView, hp: number): void {
    const w = 28;
    const y = -(view.height + 6);
    view.bar.clear().rect(-w / 2, y, w, 3).fill(0x2b0f10).rect(-w / 2, y, Math.max(0, Math.min(1, hp / view.maxHp)) * w, 3).fill(0xa3282b);
  }

  private float(side: 0 | 1, unit: number | undefined, message: string, color: number, size = 12): void {
    const view = this.views[side][unit ?? 0] ?? this.views[side][0];
    if (!view) return;
    const text = new Text({ text: message, style: { fontFamily: 'Alegreya Sans', fontSize: size, fill: color, fontWeight: '700', stroke: { color: 0x000000, width: 3 } } });
    text.anchor.set(0.5);
    // Stagger numbers that land on the same unit at the same moment so they don't overlap.
    const recent = this.floaters.filter((f) => f.life > FLOAT_MS - 250 && Math.abs(f.text.x - view.home.x) < 30).length;
    text.position.set(view.home.x + (Math.random() * 20 - 10), view.home.y - (view.height + 12) * view.scale - recent * 11);
    this.overlay.addChild(text);
    this.floaters.push({ text, life: FLOAT_MS });
  }

  // ---------- replay ----------

  private who(side: 0 | 1, unit?: number): string {
    if (side === 0) return this.names[0];
    const build = this.rightList[unit ?? 0] ?? this.summonedBuilds.get(unit ?? -1);
    const multiple = (this.result?.summary[1].units ?? 1) > 1;
    if (!build) return this.names[1];
    if (!multiple) return this.names[1];
    return `${build.name} #${(unit ?? 0) + 1}`;
  }

  private log(text: string, cls = ''): void {
    this.onLog(text, cls);
  }

  private playEvent(e: SimEvent, quiet = false): void {
    const float = quiet ? () => {} : this.float.bind(this);
    if (!quiet) this.sound(e);
    switch (e.kind) {
      case 'attack': {
        const v = this.views[e.side][e.unit ?? 0];
        if (v && !quiet) {
          v.lunge = 1;
          // normally already swinging (started early in tick); a unit that just appeared swings now
          if (v.sprite && !v.dying && v.sprite.current !== 'attack') this.playSprite(v.sprite, 'attack');
        }
        break;
      }
      case 'hit':
        if (!quiet && e.target !== undefined) {
          const t = this.views[e.target][e.targetUnit ?? 0];
          // a flinch, unless it's mid-swing or already falling
          if (t?.sprite && !t.dying && (t.sprite.current === 'idle' || t.sprite.current === 'hit')) this.playSprite(t.sprite, 'hit');
        }
        if (e.target !== undefined && e.amount !== undefined) {
          float(e.target, e.targetUnit, `${Math.round(e.amount)}${e.crit ? '!' : ''}`, DAMAGE_COLORS[e.damageType ?? 'physical'], e.crit ? 16 : 12);
          this.log(`${seconds(e.t)} ${this.who(e.side, e.unit)} → ${this.who(e.target, e.targetUnit)}: ${Math.round(e.amount)} ${e.label ?? ''}${e.crit ? ' (crit)' : ''}`);
        }
        break;
      case 'dot':
        if (e.target !== undefined && e.amount !== undefined) {
          const color = e.status === 'burn' ? DAMAGE_COLORS.fire : e.status === 'poison' ? DAMAGE_COLORS.poison : 0xb32a2e;
          float(e.target, e.targetUnit, `${Math.round(e.amount)}`, color, 10);
        }
        break;
      case 'dodge':
        float(e.side, e.unit, 'Dodge', 0xbfb29a);
        this.log(`${seconds(e.t)} ${this.who(e.side, e.unit)} dodges`);
        break;
      case 'block':
        float(e.side, e.unit, 'Block', 0xbfb29a);
        this.log(`${seconds(e.t)} ${this.who(e.side, e.unit)} blocks`);
        break;
      case 'barrier': {
        const v = this.views[e.side][e.unit ?? 0];
        if (v) {
          v.barrier = e.amount ?? 0;
          v.ward.visible = v.barrier > 0;
        }
        float(e.side, e.unit, `Barrier ${Math.round(e.amount ?? 0)}`, BARRIER_BLUE, 11);
        this.log(`${seconds(e.t)} ${this.who(e.side, e.unit)} raises a barrier of ${Math.round(e.amount ?? 0)} (${e.label})`);
        break;
      }
      case 'absorb': {
        const v = this.views[e.side][e.unit ?? 0];
        if (v) {
          v.barrier = Math.max(0, v.barrier - (e.amount ?? 0));
          v.ward.visible = v.barrier > 0.5;
        }
        float(e.side, e.unit, `(${Math.round(e.amount ?? 0)})`, BARRIER_BLUE, 10);
        break;
      }
      case 'curse':
        if (e.target !== undefined) float(e.target, e.targetUnit, e.label ?? 'Cursed', CURSE_PURPLE, 10);
        if (e.target !== undefined) this.log(`${seconds(e.t)} ${this.who(e.side, e.unit)} curses ${this.who(e.target, e.targetUnit)} (${e.label})`);
        break;
      case 'heal':
        float(e.side, e.unit, `+${Math.round(e.amount ?? 0)}`, HEAL);
        this.log(`${seconds(e.t)} ${this.who(e.side, e.unit)} heals ${Math.round(e.amount ?? 0)} (${e.label})`);
        break;
      case 'status':
        if (e.target !== undefined) float(e.target, e.targetUnit, `${e.label} ×${e.stacks}`, 0xbfb29a, 10);
        break;
      case 'immune':
        float(e.side, e.unit, `Immune: ${e.status}`, GOLD, 10);
        break;
      case 'trigger':
        this.log(`${seconds(e.t)} ${e.label}`);
        break;
      case 'relic':
        float(e.side, e.unit, e.label?.split(':')[0] ?? 'Relic', GOLD, 12);
        this.log(`${seconds(e.t)} Relic, ${e.label}`, 'relic');
        break;
      case 'cancel':
        float(e.side, e.unit, 'Cancelled!', GOLD, 12);
        this.log(`${seconds(e.t)} ${e.label}`, 'relic');
        break;
      case 'summon': {
        const unit = e.unit ?? this.views[1].length;
        const build = this.summonedBuilds.get(unit);
        this.views[e.side][unit] = this.makeUnit(e.side, unit, build, e.unitHp[e.side][unit] ?? 1);
        float(e.side, unit, 'Summoned!', GOLD, 12);
        this.sideBars[e.side].maxHp += e.unitHp[e.side][unit] ?? 0;
        this.log(`${seconds(e.t)} ${e.label} is summoned`, 'relic');
        break;
      }
      case 'suddenDeath':
        this.log(`${seconds(e.t)} SUDDEN DEATH`, 'death');
        break;
      case 'death': {
        const v = this.views[e.side][e.unit ?? 0];
        if (v) {
          v.dying = true;
          v.bar.visible = false;
          if (v.sprite) this.playSprite(v.sprite, 'death', quiet);
        }
        this.log(`${seconds(e.t)} ${this.who(e.side, e.unit)} falls`, 'death');
        break;
      }
    }
    this.setSideHp(0, e.hp[0]);
    this.setSideHp(1, e.hp[1]);
    for (const side of [0, 1] as const) {
      e.unitHp[side].forEach((hp, i) => {
        const v = this.views[side][i];
        if (v) this.setUnitHp(v, hp);
      });
    }
  }

  /** Switches a sprite to an animation. Attacks and flinches play once and fall back to idle; a death
   * stops on its last frame (the corpse). `instant` jumps straight to the end (skipping the replay). */
  private playSprite(s: UnitSprite, anim: SpriteAnim, instant = false): void {
    const frames = s.sheet.frames.get(`${s.facing}:${anim}`);
    if (!frames?.length) return;
    s.current = anim;
    s.anim.textures = frames;
    s.anim.loop = anim === 'idle';
    s.anim.onComplete = anim === 'attack' || anim === 'hit' ? () => this.playSprite(s, 'idle') : undefined;
    if (instant) s.anim.gotoAndStop(frames.length - 1);
    else s.anim.gotoAndPlay(0);
    this.syncLayer(s);
  }

  /** Starts each sprite's swing early, so its impact frame lands when the attack does. */
  private startSwings(): void {
    const LOOKAHEAD = 1500;
    for (let i = this.swingCursor; i < this.swings.length; i++) {
      const sw = this.swings[i]!;
      if (sw.t > this.playMs + LOOKAHEAD) break;
      if (sw.started) continue;
      const v = this.views[sw.side][sw.unit];
      const s = v?.sprite;
      if (!v || !s) {
        if (sw.t <= this.playMs) sw.started = true; // the attack event itself handles it
        continue;
      }
      const lead = (s.sheet.impact / (s.sheet.fps.attack ?? 16)) * 1000;
      if (sw.t - lead <= this.playMs) {
        sw.started = true;
        if (!v.dying) this.playSprite(s, 'attack');
      }
    }
    while (this.swingCursor < this.swings.length && this.swings[this.swingCursor]!.started) this.swingCursor++;
  }

  private finish(): void {
    if (!this.result || this.finished) return;
    this.finished = true;
    this.onFinish(this.result);
  }

  /** Launches, moves and clears projectiles; each lands on its hit. */
  private flyShots(): void {
    for (const shot of this.shots) {
      if (shot.done || this.playMs < shot.t - SHOT_MS) continue;
      const from = this.views[shot.side][shot.unit];
      const to = this.views[shot.target][shot.targetUnit];
      if (!from?.bolt || !to || this.playMs >= shot.t) {
        shot.done = true;
        shot.g?.destroy();
        shot.g = undefined;
        continue;
      }
      if (!shot.g) {
        shot.g = new Graphics();
        const c = from.bolt;
        if (from.bolt === 0xe6dcc0) shot.g.moveTo(-9, 0).lineTo(7, 0).stroke({ color: c, width: 1.6 }).poly([7, -2.5, 11, 0, 7, 2.5]).fill(c);
        else shot.g.circle(0, 0, 6).fill({ color: c, alpha: 0.25 }).circle(0, 0, 3.2).fill({ color: c, alpha: 0.95 });
        this.overlay.addChild(shot.g);
      }
      const k = 1 - (shot.t - this.playMs) / SHOT_MS;
      const ax = from.home.x, ay = from.home.y - from.height * 0.55 * from.scale;
      const bx = to.home.x, by = to.home.y - to.height * 0.5 * to.scale;
      const arc = from.bolt === 0xe6dcc0 ? Math.sin(k * Math.PI) * 18 : 0;
      shot.g.position.set(ax + (bx - ax) * k, ay + (by - ay) * k - arc);
      shot.g.rotation = Math.atan2(by - ay - (from.bolt === 0xe6dcc0 ? Math.cos(k * Math.PI) * 18 * Math.PI : 0), bx - ax);
    }
  }

  private tick(dt: number): void {
    const result = this.result;
    if (result && !this.finished) {
      this.playMs += dt * this.speed;
      this.startSwings();
      this.flyShots();
      while (this.cursor < result.events.length && (result.events[this.cursor]?.t ?? Infinity) <= this.playMs) {
        const e = result.events[this.cursor];
        if (e) this.playEvent(e);
        this.cursor++;
      }
      if (this.cursor >= result.events.length && this.playMs >= result.durationMs + 600) this.finish();
    }

    for (const side of [0, 1] as const) {
      for (const view of this.views[side]) {
        if (!view) continue;
        view.lunge = Math.max(0, view.lunge - (dt * this.speed) / 160);
        // A sprite swings its own weapon, so it only steps in a little.
        const push = Math.sin(view.lunge * Math.PI) * (view.sprite ? 6 : 14);
        if (view.sprite) {
          const fps = view.sprite.sheet.fps[view.sprite.current] ?? 8;
          view.sprite.anim.animationSpeed = (fps / 60) * this.speed;
        }
        view.root.position.set(view.home.x + view.facing.x * push, view.home.y + view.facing.y * push);
        if (view.dying && view.sprite) {
          // the corpse stays on the floor, darkening a little
          view.root.alpha = Math.max(0.7, view.root.alpha - dt / 3000);
        } else if (view.dying) {
          view.root.alpha = Math.max(0.25, view.root.alpha - dt / 800);
          view.root.rotation = Math.min(1.2, Math.abs(view.root.rotation) + dt / 500) * (side === 0 ? -1 : 1);
        }
      }
    }

    for (let i = this.floaters.length - 1; i >= 0; i--) {
      const f = this.floaters[i];
      if (!f) continue;
      f.life -= dt;
      f.text.y -= dt * 0.03;
      f.text.alpha = Math.max(0, f.life / FLOAT_MS);
      if (f.life <= 0) {
        f.text.destroy();
        this.floaters.splice(i, 1);
      }
    }
  }
}

/** The monster id behind a build, if it is a monster. */
export function monsterId(build: Build): string {
  return build.monsterId ?? Object.values(MONSTERS).find((m) => m.name === build.name)?.id ?? '';
}
