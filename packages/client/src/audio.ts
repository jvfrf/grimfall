/**
 * Sound: music, ambience, effects, interface sounds and voices, played with the Web Audio API.
 *
 * Every moment that can make a sound is a cue in data/audio.json (how loud, how often, which volume
 * slider). A cue plays the files named after it in src/audio/: cue `hit.fire` plays audio/hit/fire.ogg
 * or picks one of audio/hit/fire_1.ogg, fire_2.ogg, … A cue with no files stays silent, so sounds can
 * be added one at a time and the game never plays a stand-in.
 *
 * Voices: one at a time (a new line waits its turn or is dropped if a line is still playing), and each
 * cue has its own cooldown and chance so barks stay occasional.
 */
import audioJson from '../../../data/audio.json';

export type Bus = 'music' | 'ambience' | 'sfx' | 'ui' | 'voice';

interface CueDef {
  bus: Bus;
  what: string;
  volume?: number;
  pitch?: number;
  chance?: number;
  cooldownMs?: number;
  loop?: boolean;
  fallback?: string;
}

interface AudioData {
  defaultWeapon: Record<string, string>;
  monsterSwing: Record<string, string>;
  /** Armour equip sounds by material, matched on the item's name then its base's (see sounds.ts). */
  equipMaterials: { order: [string, string[]][]; default: string };
  cues: Record<string, CueDef>;
}

export const AUDIO = audioJson as unknown as AudioData;

/** Volumes, 0 to 1, as kept in the settings. */
export interface Volumes {
  master: number;
  music: number;
  sfx: number;
  voice: number;
  muted: boolean;
}

export const DEFAULT_VOLUMES: Volumes = { master: 0.8, music: 0.6, sfx: 0.8, voice: 0.9, muted: false };

// The files: audio/hit/fire_2.ogg belongs to cue hit.fire.
const found = import.meta.glob<string>('./audio/**/*.{ogg,mp3,wav,m4a}', { eager: true, query: '?url', import: 'default' });
const FILES = new Map<string, string[]>();
for (const [path, url] of Object.entries(found)) {
  const cue = path
    .replace(/^\.\/audio\//, '')
    .replace(/\.(ogg|mp3|wav|m4a)$/, '')
    .replace(/_\d+$/, '')
    .split('/')
    .join('.');
  FILES.set(cue, [...(FILES.get(cue) ?? []), url]);
}

/** Whether a cue (or its fallback) has any sound to play. */
export function hasSound(cue: string): boolean {
  return Boolean(resolve(cue));
}

function resolve(cue: string): string | undefined {
  for (let c: string | undefined = cue, n = 0; c && n < 4; c = AUDIO.cues[c]?.fallback, n++) if (FILES.get(c)?.length) return c;
  return undefined;
}

let ctx: AudioContext | null = null;
let master: GainNode;
const buses = {} as Record<Bus, GainNode>;
let volumes: Volumes = { ...DEFAULT_VOLUMES };
const buffers = new Map<string, Promise<AudioBuffer | null>>();
const lastPlayed = new Map<string, number>();
const lastVariant = new Map<string, string>();
/** Effects playing now, to keep a fast fight from piling up dozens. */
let playing = 0;
const MAX_SFX = 14;
let voiceBusyUntil = 0;
/** The voice line playing now, so a new line can cut it off. */
let voiceNow: { src: AudioBufferSourceNode; gain: GainNode } | null = null;
let voiceTicket = 0;

/** Stops the voice line that's playing (a quick fade, no click). */
export function stopVoice(): void {
  if (!ctx || !voiceNow) return;
  const { src, gain } = voiceNow;
  gain.gain.setTargetAtTime(0, ctx.currentTime, 0.02);
  try {
    src.stop(ctx.currentTime + 0.12);
  } catch {
    /* already stopped */
  }
  voiceNow = null;
  voiceBusyUntil = 0;
}

function now(): number {
  return performance.now();
}

/** Starts the audio on the first click or key press (browsers don't allow sound before one). */
export function initAudio(initial: Volumes): void {
  volumes = { ...DEFAULT_VOLUMES, ...initial };
  const start = (): void => {
    if (!ctx) {
      const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctx) return;
      ctx = new Ctx();
      master = ctx.createGain();
      master.connect(ctx.destination);
      for (const bus of ['music', 'ambience', 'sfx', 'ui', 'voice'] as Bus[]) {
        buses[bus] = ctx.createGain();
        buses[bus].connect(master);
      }
      applyVolumes();
      // Anything asked for before the first click starts now (the title or camp music).
      if (wantedMusic) playLoop('music', wantedMusic);
      if (wantedAmbience) playLoop('ambience', wantedAmbience);
    }
    if (ctx.state === 'suspended') void ctx.resume();
  };
  for (const ev of ['pointerdown', 'keydown']) window.addEventListener(ev, start, { capture: true });
}

export function setVolumes(v: Volumes): void {
  volumes = { ...v };
  applyVolumes();
}

function applyVolumes(): void {
  if (!ctx) return;
  master.gain.value = volumes.muted ? 0 : volumes.master;
  buses.music.gain.value = volumes.music;
  buses.ambience.gain.value = volumes.music;
  buses.sfx.gain.value = volumes.sfx;
  buses.ui.gain.value = volumes.sfx;
  buses.voice.gain.value = volumes.voice;
}

function load(url: string): Promise<AudioBuffer | null> {
  let p = buffers.get(url);
  if (!p) {
    p = fetch(url)
      .then((r) => r.arrayBuffer())
      .then((data) => ctx!.decodeAudioData(data))
      .catch((err) => {
        console.warn('Sound failed to load', url, err);
        return null;
      });
    buffers.set(url, p);
  }
  return p;
}

/** Picks a file for a cue, not the same one twice running when there are several. */
function pick(cue: string): string | undefined {
  const files = FILES.get(cue);
  if (!files?.length) return undefined;
  const choices = files.length > 1 ? files.filter((f) => f !== lastVariant.get(cue)) : files;
  const url = choices[Math.floor(Math.random() * choices.length)]!;
  lastVariant.set(cue, url);
  return url;
}

export interface PlayOptions {
  /** Extra volume factor (0-1). */
  volume?: number;
  /** Ignore the cue's chance (it must play). */
  always?: boolean;
  /** Voices only: cut off the line that's playing and say this one (the last thing clicked wins). */
  interrupt?: boolean;
}

/** Plays a cue once. Silent when the cue has no files, audio hasn't started, or it's on cooldown. */
export function play(name: string, opts: PlayOptions = {}): void {
  if (!ctx || volumes.muted) return;
  const def = AUDIO.cues[name];
  const cue = resolve(name);
  if (!def || !cue) return;
  const t = now();
  if (def.cooldownMs && t - (lastPlayed.get(name) ?? -1e9) < def.cooldownMs) return;
  if (!opts.always && def.chance !== undefined && Math.random() > def.chance) return;
  if (def.bus === 'voice' && opts.interrupt) stopVoice();
  if (def.bus === 'voice' && t < voiceBusyUntil) return;
  if ((def.bus === 'sfx' || def.bus === 'ui') && playing >= MAX_SFX) return;
  const url = pick(cue);
  if (!url) return;
  lastPlayed.set(name, t);
  if (def.bus === 'voice') voiceBusyUntil = t + 4000; // until we know how long the line is
  const ticket = def.bus === 'voice' ? ++voiceTicket : 0;
  if (def.bus === 'sfx' || def.bus === 'ui') playing++;
  void load(url).then((buffer) => {
    if (!buffer || !ctx) {
      if (def.bus === 'sfx' || def.bus === 'ui') playing--;
      return;
    }
    if (def.bus === 'voice' && ticket !== voiceTicket) return; // a newer line was asked for while this one loaded
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    if (def.pitch) src.playbackRate.value = 1 + (Math.random() * 2 - 1) * def.pitch;
    const gain = ctx.createGain();
    gain.gain.value = (def.volume ?? 1) * (opts.volume ?? 1);
    src.connect(gain).connect(buses[def.bus]);
    src.onended = () => {
      if (def.bus === 'sfx' || def.bus === 'ui') playing--;
      if (voiceNow?.src === src) voiceNow = null;
    };
    if (def.bus === 'voice') {
      voiceBusyUntil = now() + buffer.duration * 1000 + 250;
      voiceNow = { src, gain };
    }
    src.start();
  });
}

// ---------- music and ambience: one loop each, crossfaded ----------

interface Loop {
  cue: string;
  src: AudioBufferSourceNode;
  gain: GainNode;
}

const loops: Partial<Record<'music' | 'ambience', Loop>> = {};
let wantedMusic: string | null = null;
let wantedAmbience: string | null = null;
const FADE = 1.2;

/** Changes the music (null: silence). The same cue keeps playing without restarting. */
export function music(name: string | null): void {
  wantedMusic = name;
  playLoop('music', name);
}

/** Changes the background ambience (null: none). */
export function ambience(name: string | null): void {
  wantedAmbience = name;
  playLoop('ambience', name);
}

function playLoop(kind: 'music' | 'ambience', name: string | null): void {
  if (!ctx) return;
  const cue = name ? resolve(name) : undefined;
  const current = loops[kind];
  if (current && current.cue === cue) return;
  if (current) {
    const g = current.gain.gain;
    g.setValueAtTime(g.value, ctx.currentTime);
    g.linearRampToValueAtTime(0, ctx.currentTime + FADE);
    current.src.stop(ctx.currentTime + FADE + 0.05);
    delete loops[kind];
  }
  if (!cue || !name) return;
  const url = pick(cue);
  if (!url) return;
  const def = AUDIO.cues[name]!;
  void load(url).then((buffer) => {
    // the music may have changed again while this loaded
    if (!buffer || !ctx || (kind === 'music' ? wantedMusic : wantedAmbience) !== name || loops[kind]) return;
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, ctx.currentTime);
    gain.gain.linearRampToValueAtTime(def.volume ?? 1, ctx.currentTime + FADE);
    src.connect(gain).connect(buses[kind]);
    src.start();
    loops[kind] = { cue, src, gain };
  });
}

/** The cue for a fighter's attack sound: their weapon, a monster's own way of attacking, or a fist. */
export function swingCue(build: { classId: string; monsterId?: string; items: { slot: string; baseId?: string; offHandWeapon?: boolean }[] }, weaponLook: string | undefined): string {
  if (build.monsterId) return `swing.${AUDIO.monsterSwing[build.monsterId] ?? 'claw'}`;
  return `swing.${weaponLook ?? AUDIO.defaultWeapon[build.classId] ?? 'unarmed'}`;
}
