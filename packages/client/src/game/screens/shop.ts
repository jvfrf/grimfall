/**
 * The Ash shop (online): looks only, bought with Ash earned in play (data/skins.json, data/shop.json).
 * Three tabs: skins (three per class: a new look for that class), looks (armour dyes, camp fires,
 * chest looks, banners: one of each worn) and titles (one worn, beside your name). A grid on the left,
 * the picked item large on the right with what it does and its button; buying takes a second click.
 */
import { CLASSES } from '@grimfall/core';
import { ashMarkStyle, bannerSvg, chestFigure, chestStyle, cosmeticCss, fireArt, fireLogsArt } from '../../cosmetics';
import { artInfo } from '../../sprites';
import { esc } from '../format';
import { api, online, refreshMe } from '../online';
import { toast } from '../ui';

interface ShopSkin {
  id: string;
  name: string;
  classId: string;
  price: number;
  owned: boolean;
  worn: boolean;
  forSale: boolean;
  locked: string | null;
  look: string | null;
  palette: string[];
}

interface ShopTitle {
  id: string;
  name: string;
  price: number | null;
  owned: boolean;
  locked: string | null;
}

type Kind = 'dye' | 'fire' | 'chest' | 'banner';

interface ShopCosmetic {
  id: string;
  kind: Kind;
  name: string;
  text: string;
  price: number;
  owned: boolean;
  worn: boolean;
  locked: string | null;
  filter?: Record<string, number>;
  colors?: Record<string, string>;
  banner?: { field: string; charge: string; sign: string };
}

type Tab = 'skins' | 'looks' | 'titles';

export const shop = {
  open: false,
  loading: false,
  ash: 0,
  worn: null as string | null,
  titles: [] as ShopTitle[],
  skins: [] as ShopSkin[],
  cosmetics: [] as ShopCosmetic[],
  tab: 'skins' as Tab,
  /** The item shown large on the right, per tab. */
  picked: { skins: '', looks: '', titles: '' } as Record<Tab, string>,
  /** The class a dye is shown on. */
  dyeClass: 'reaver',
  /** An item whose Buy was clicked once: the next click buys it. */
  confirm: '',
};

async function load(render: () => void): Promise<void> {
  shop.loading = true;
  render();
  try {
    const res = await api<{ ash: number; worn: string | null; titles: ShopTitle[]; skins: ShopSkin[]; cosmetics?: ShopCosmetic[] }>('GET', '/shop');
    Object.assign(shop, { ...res, cosmetics: res.cosmetics ?? [] });
  } catch (err) {
    toast(err instanceof Error ? err.message : 'Can\'t reach the server', 'error');
  } finally {
    shop.loading = false;
    render();
  }
}

export async function openShop(render: () => void, tab?: Tab): Promise<void> {
  shop.open = true;
  shop.confirm = '';
  if (tab) shop.tab = tab;
  await load(render);
}

const CLASS_IDS = (): string[] => Object.keys(CLASSES);
const className = (id: string): string => CLASSES[id]?.name ?? id;

/** An idling camp figure, scaled, optionally recoloured or shown as a dark shape. */
export function figure(name: string, scale: number, filter = ''): string {
  const art = artInfo(name);
  if (!art) return '';
  const { cell, rows } = art.json;
  const frames = rows['front:idle']?.frames ?? 1;
  const style = [
    `width:${cell}px`, `height:${cell}px`, `background-image:url('${art.url}')`, `--frames:${frames}`, `--cell:${cell}px`,
    `animation-duration:${(frames / 6).toFixed(2)}s`, filter ? `filter:${filter}` : '',
  ].filter(Boolean).join(';');
  return `<span class="store-fig" style="--s:${scale}"><span class="npc-sprite" style="${style}"></span></span>`;
}

/** The palette colour that stands out most (for a dark shape's glow). */
export function accent(palette: string[]): string {
  let best = palette[0] ?? '#c9a24a';
  let score = -1;
  for (const hex of palette) {
    const n = parseInt(hex.slice(1), 16);
    const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    const s = max ? (max - min) / max : 0;
    if (s * max > score) { score = s * max; best = hex; }
  }
  return best;
}

/** A skin's own figure if its art is in; otherwise its class's, as a dark shape lit in the skin's colours. */
function skinFigure(k: ShopSkin, scale: number): string {
  const own = figure(`${k.id}_${k.classId}_medium_camp`, scale);
  if (own) return own;
  return figure(`${k.classId}_medium_camp`, scale, `brightness(0) drop-shadow(0 0 ${Math.round(3 * scale)}px ${accent(k.palette)})`);
}

const skinReady = (k: ShopSkin): boolean => k.forSale || k.owned;
function tierOf(k: ShopSkin): string {
  const prices = [...new Set(shop.skins.filter((s) => s.classId === k.classId).map((s) => s.price))].sort((a, b) => a - b);
  return ['Common', 'Rare', 'Prestige'][prices.indexOf(k.price)] ?? '';
}

function swatches(palette: string[]): string {
  return `<span class="swatches">${palette.map((c) => `<i style="background:${esc(c)}"></i>`).join('')}</span>`;
}

/** A card's corner note: worn, owned, locked, coming soon, or the price. */
function tag(o: { owned: boolean; worn: boolean; locked: string | null; price: number | null; soon?: boolean }): string {
  if (o.worn) return '<span class="store-tag worn">Worn</span>';
  if (o.owned) return '<span class="store-tag owned">Owned</span>';
  if (o.soon) return '<span class="store-tag soon">Coming soon</span>';
  if (o.locked) return `<span class="store-tag locked">🔒 ${o.price ?? ''}</span>`;
  if (o.price === null) return '<span class="store-tag owned">Earned</span>';
  return `<span class="store-tag price ${o.price > shop.ash ? 'short' : ''}">${o.price}</span>`;
}

function card(tab: Tab, id: string, inner: string, state: string): string {
  const on = shop.picked[tab] === id;
  return `<button class="store-card ${state} ${on ? 'on' : ''}" data-action="store-pick" data-id="${esc(id)}">${inner}</button>`;
}

// ---------- skins ----------

function skinsGrid(): string {
  const cols = CLASS_IDS().map((c) => {
    const list = shop.skins.filter((k) => k.classId === c).sort((a, b) => a.price - b.price);
    return `<div class="store-col"><div class="store-col-head">${esc(className(c))}</div>${list
      .map((k) => card('skins', k.id, `${skinFigure(k, 0.9)}<span class="store-name">${esc(k.name)}</span>${tag({ ...k, soon: !skinReady(k) })}`, `${k.worn ? 'worn' : ''} ${skinReady(k) ? '' : 'soon'}`))
      .join('')}</div>`;
  });
  return `<div class="store-skins">${cols.join('')}</div>`;
}

function skinDetail(k: ShopSkin): string {
  const ready = skinReady(k);
  const action = k.worn
    ? `<button data-action="store-skin-off" data-class="${esc(k.classId)}">Take it off</button>`
    : k.owned
      ? `<button class="primary" data-action="store-skin-wear" data-id="${esc(k.id)}" data-class="${esc(k.classId)}">Wear it</button>`
      : !ready
        ? '<p class="muted small">Its art is still being painted: it goes on sale when it\'s ready.</p>'
        : buyButton(k.id, k.price, k.locked);
  return `<div class="store-stage skin-stage" style="--glow:${accent(k.palette)}">${skinFigure(k, 2)}${ready ? '' : '<span class="stage-note">Preview: art coming soon</span>'}</div>
    <h2 class="store-title">${esc(k.name)}</h2>
    <div class="store-sub">${esc(className(k.classId))} · ${tierOf(k)} skin · ${swatches(k.palette)}</div>
    ${k.look ? `<p class="store-text">${esc(cap(k.look))}.</p>` : ''}
    <p class="muted small">Worn from your next run as ${esc(className(k.classId))}, in camp and in fights, in every armour, and by the Kings you crown with it.</p>
    <div class="store-actions">${action}</div>`;
}

const cap = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1);

// ---------- looks (cosmetics) ----------

const KIND_LABEL: Record<Kind, [string, string]> = {
  dye: ['Armour dyes', 'Recolours your hero: in camp, in fights, and on your Kings.'],
  fire: ['Camp fires', 'Changes the colour of your camp fire.'],
  chest: ['Chests', 'Repaints the chests you open after each fight.'],
  banner: ['Banners', 'A heraldic banner before your name on the leaderboards and on your Kings.'],
};

/** A cosmetic's little picture. */
export function lookPreview(c: { id: string; kind: Kind }, big = false): string {
  switch (c.kind) {
    case 'dye':
      return figure(`${shop.dyeClass}_medium_camp`, big ? 2 : 0.8, cosmeticCss(c.id));
    case 'fire':
      return fireArt()
        ? `<span class="store-fire art ${big ? 'big' : ''}"><span class="fire-glow"></span>${fireLogsArt()}<span class="fire-flames" style="filter:${cosmeticCss(c.id) || 'none'}">${fireArt()}</span></span>`
        : `<span class="store-fire ${big ? 'big' : ''}" style="filter:${cosmeticCss(c.id) || 'none'}"><span class="fire-glow"></span><span class="flame f1"></span><span class="flame f2"></span><span class="flame f3"></span><span class="logs"></span></span>`;
    case 'chest':
      return `<span class="store-chest ${big ? 'big' : ''}" style="${chestStyle(c.id)}"><span class="chest-body">${chestFigure(c.id)}</span></span>`;
    case 'banner':
      return bannerSvg(c.id, big ? 110 : 44);
  }
}

function looksGrid(): string {
  return (Object.keys(KIND_LABEL) as Kind[])
    .map((kind) => {
      const list = shop.cosmetics.filter((c) => c.kind === kind);
      if (!list.length) return '';
      return `<div class="store-row"><div class="store-row-head">${KIND_LABEL[kind][0]}</div><div class="store-row-cards">${list
        .map((c) => card('looks', c.id, `<span class="store-pic">${lookPreview(c)}</span><span class="store-name">${esc(c.name)}</span>${tag(c)}`, `${c.worn ? 'worn' : ''} kind-${c.kind}`))
        .join('')}</div></div>`;
    })
    .join('');
}

function lookDetail(c: ShopCosmetic): string {
  const action = c.worn
    ? `<button data-action="store-look-off" data-kind="${c.kind}">Take it off</button>`
    : c.owned
      ? `<button class="primary" data-action="store-look-wear" data-id="${esc(c.id)}" data-kind="${c.kind}">Wear it</button>`
      : buyButton(c.id, c.price, c.locked);
  const classes = c.kind === 'dye'
    ? `<div class="store-chips">${CLASS_IDS().map((id) => `<button class="mini ${id === shop.dyeClass ? 'on' : ''}" data-action="store-dye-class" data-class="${esc(id)}">${esc(className(id))}</button>`).join('')}</div>`
    : '';
  const example = c.kind === 'banner'
    ? `<div class="store-example">${bannerSvg(c.id, 16)}<b>${esc(myName())}</b> <span class="muted">· Round 14</span></div>`
    : '';
  const when = c.kind === 'dye' ? 'From your next online run.' : c.kind === 'banner' ? 'Shown as soon as you wear it (not while you play as "Anonymous King").' : 'Shown as soon as you wear it.';
  return `<div class="store-stage look-stage kind-${c.kind}">${lookPreview(c, true)}</div>
    ${classes}
    <h2 class="store-title">${esc(c.name)}</h2>
    <div class="store-sub">${esc(KIND_LABEL[c.kind][0].replace(/s$/, ''))}</div>
    <p class="store-text">${esc(c.text)}</p>${example}
    <p class="muted small">${KIND_LABEL[c.kind][1]} ${when} One of each kind is worn at a time.</p>
    <div class="store-actions">${action}</div>`;
}

// ---------- titles ----------

const myName = (): string => online.me?.user.name || 'You';
const titled = (title: string): string => (/^of\b/i.test(title) ? `${myName()} ${title}` : `${myName()}, ${title}`);

function titlesGrid(): string {
  return `<div class="store-titles">${shop.titles
    .map((t) => card('titles', t.id, `<span class="store-name title-name">${esc(t.name)}</span><span class="muted small">${esc(titled(t.name))}</span>${tag({ ...t, worn: shop.worn === t.id })}`, shop.worn === t.id ? 'worn' : ''))
    .join('')}</div>`;
}

function titleDetail(t: ShopTitle): string {
  const worn = shop.worn === t.id;
  const action = worn
    ? '<button data-action="store-title-wear" data-id="">Take it off</button>'
    : t.owned
      ? `<button class="primary" data-action="store-title-wear" data-id="${esc(t.id)}">Wear it</button>`
      : buyButton(t.id, t.price ?? 0, t.locked);
  return `<div class="store-stage title-stage"><div class="store-example big">${bannerSvg(online.me?.cosmetics?.banner, 22)}<b>${esc(titled(t.name))}</b></div></div>
    <h2 class="store-title">${esc(t.name)}</h2>
    <div class="store-sub">${t.price === null ? 'Earned with a season placement' : 'Title'}</div>
    <p class="muted small">Shown after your name on the leaderboards and to players who challenge your Kings. One is worn at a time.</p>
    <div class="store-actions">${action}</div>`;
}

// ---------- the screen ----------

function buyButton(id: string, price: number, locked: string | null): string {
  if (locked) return `<p class="warn small">🔒 ${esc(locked)} first.</p><button disabled>Buy · ${price} Ash</button>`;
  if (price > shop.ash) return `<button disabled>Buy · ${price} Ash</button><p class="muted small">You need ${price - shop.ash} more Ash.</p>`;
  if (shop.confirm === id) {
    return `<button class="primary glow" data-action="store-buy" data-id="${esc(id)}">Spend ${price} Ash?</button>
      <button data-action="store-cancel">Not yet</button>`;
  }
  return `<button class="primary" data-action="store-buy" data-id="${esc(id)}">Buy · ${price} Ash</button>`;
}

/** The picked item on this tab (the worn one, or the first, until one is clicked). */
function pickedDetail(): string {
  const tab = shop.tab;
  if (tab === 'skins') {
    const k = shop.skins.find((s) => s.id === shop.picked.skins) ?? shop.skins.find((s) => s.worn) ?? shop.skins[0];
    return k ? skinDetail(k) : '';
  }
  if (tab === 'looks') {
    const c = shop.cosmetics.find((s) => s.id === shop.picked.looks) ?? shop.cosmetics.find((s) => s.worn) ?? shop.cosmetics[0];
    return c ? lookDetail(c) : '';
  }
  const t = shop.titles.find((s) => s.id === shop.picked.titles) ?? shop.titles.find((s) => s.id === shop.worn) ?? shop.titles[0];
  return t ? titleDetail(t) : '';
}

function syncPicked(): void {
  // highlight the card whose detail is shown
  if (!shop.picked.skins) shop.picked.skins = (shop.skins.find((s) => s.worn) ?? shop.skins[0])?.id ?? '';
  if (!shop.picked.looks) shop.picked.looks = (shop.cosmetics.find((s) => s.worn) ?? shop.cosmetics[0])?.id ?? '';
  if (!shop.picked.titles) shop.picked.titles = (shop.titles.find((s) => s.id === shop.worn) ?? shop.titles[0])?.id ?? '';
}

export function shopHtml(): string {
  syncPicked();
  const tabs: [Tab, string, number][] = [
    ['skins', 'Skins', shop.skins.length],
    ['looks', 'Looks', shop.cosmetics.length],
    ['titles', 'Titles', shop.titles.length],
  ];
  const grid = shop.loading && !shop.skins.length
    ? '<p class="muted">Opening the shop…</p>'
    : shop.tab === 'skins' ? skinsGrid() : shop.tab === 'looks' ? looksGrid() : titlesGrid();
  return `<div class="screen store-screen">
    <header class="store-top">
      <h1 class="logo small-logo">THE ASH SHOP</h1>
      <nav class="store-tabs">${tabs.map(([id, label, n]) => `<button class="store-tab ${shop.tab === id ? 'active' : ''}" data-action="store-tab" data-tab="${id}">${label} <span class="muted small">${n}</span></button>`).join('')}</nav>
      <div class="ash-purse" title="Ash: earned in online play, spent here"><span class="ash-mark" style="${ashMarkStyle()}"></span><b>${shop.ash}</b><span class="small">Ash</span></div>
    </header>
    <div class="store-body">
      <section class="store-grid">${grid}</section>
      <aside class="store-detail">${pickedDetail()}</aside>
    </div>
    <footer class="store-foot">
      <span class="small muted">Earn Ash online: <b class="gold">3</b> for every round a run reaches · <b class="gold">75</b> for crowning a King · tribute each time one of your Kings holds the throne · Hardcore pays double. Looks only: nothing here makes you stronger.</span>
      <button data-action="shop-back">Back</button>
    </footer>
  </div>`;
}

async function call(path: string, body: unknown, done?: string): Promise<void> {
  try {
    await api('POST', path, body);
    if (done) toast(done, 'good');
  } catch (err) {
    toast(err instanceof Error ? err.message : 'That did not work', 'error');
  }
}

/** Returns false when the click was not the shop's. */
export async function onShopAction(action: string | undefined, target: HTMLElement, render: () => void): Promise<boolean> {
  const el = target.closest<HTMLElement>('[data-action]');
  const id = el?.dataset.id ?? '';
  const after = async (): Promise<void> => {
    shop.confirm = '';
    await load(render);
  };
  switch (action) {
    case 'store-tab':
      shop.tab = (el?.dataset.tab as Tab) ?? 'skins';
      shop.confirm = '';
      render();
      return true;
    case 'store-pick':
      shop.picked[shop.tab] = id;
      shop.confirm = '';
      render();
      return true;
    case 'store-dye-class':
      shop.dyeClass = el?.dataset.class ?? shop.dyeClass;
      render();
      return true;
    case 'store-cancel':
      shop.confirm = '';
      render();
      return true;
    case 'store-buy': {
      if (shop.confirm !== id) {
        shop.confirm = id;
        render();
        return true;
      }
      if (shop.tab === 'skins') await call('/shop/buy-skin', { id }, 'Bought: you\'ll wear it from your next run with that class');
      else if (shop.tab === 'looks') {
        await call('/shop/buy-cosmetic', { id }, 'Bought, and you are wearing it');
        await refreshMe().catch(() => null);
      } else await call('/shop/buy', { id }, 'Bought, and you are wearing it');
      await after();
      return true;
    }
    case 'store-skin-wear':
    case 'store-skin-off':
      await call('/shop/wear-skin', { classId: el?.dataset.class ?? '', id: action === 'store-skin-wear' ? id : null });
      await after();
      return true;
    case 'store-look-wear':
    case 'store-look-off':
      await call('/shop/wear-cosmetic', { kind: el?.dataset.kind ?? '', id: action === 'store-look-wear' ? id : null });
      await refreshMe().catch(() => null);
      await after();
      return true;
    case 'store-title-wear':
      await call('/shop/wear', { id: id || null });
      await refreshMe().catch(() => null);
      await after();
      return true;
    case 'shop-back':
      shop.open = false;
      shop.confirm = '';
      render();
      return true;
    default:
      return false;
  }
}
