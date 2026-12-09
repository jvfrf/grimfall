/**
 * The Ash shop (online): skins (data/skins.json, once marked for sale) and cosmetic titles bought with
 * Ash earned in play, and the titles earned by
 * season placement. One is worn at a time; it shows beside your name on the boards and to challengers.
 */
import { CLASSES } from '@grimfall/core';
import { esc } from '../format';
import { artInfo } from '../../sprites';
import { api } from '../online';
import { toast } from '../ui';

interface ShopSkin {
  id: string;
  name: string;
  classId: string;
  price: number;
  owned: boolean;
  worn: boolean;
}

interface ShopTitle {
  id: string;
  name: string;
  price: number | null;
  owned: boolean;
  locked: string | null;
}

export const shop = {
  open: false,
  loading: false,
  ash: 0,
  worn: null as string | null,
  titles: [] as ShopTitle[],
  skins: [] as ShopSkin[],
};

async function load(render: () => void): Promise<void> {
  shop.loading = true;
  render();
  try {
    const res = await api<{ ash: number; worn: string | null; titles: ShopTitle[]; skins: ShopSkin[] }>('GET', '/shop');
    Object.assign(shop, res);
  } catch (err) {
    toast(err instanceof Error ? err.message : 'Can\'t reach the server', 'error');
  } finally {
    shop.loading = false;
    render();
  }
}

export async function openShop(render: () => void): Promise<void> {
  shop.open = true;
  await load(render);
}

function row(t: ShopTitle): string {
  const worn = shop.worn === t.id;
  const action = worn
    ? '<button data-action="shop-wear" data-id="">Take off</button>'
    : t.owned
      ? `<button data-action="shop-wear" data-id="${esc(t.id)}">Wear</button>`
      : t.locked
        ? `<span class="muted small">${esc(t.locked)}</span>`
        : `<button data-action="shop-buy" data-id="${esc(t.id)}" ${t.price !== null && t.price > shop.ash ? 'disabled' : ''}>Buy · ${t.price} Ash</button>`;
  return `<tr class="${worn ? 'worn' : ''}"><td>${esc(t.name)}</td><td class="muted small">${t.price === null ? 'Earned' : t.owned ? 'Owned' : ''}${worn ? ' · worn' : ''}</td><td>${action}</td></tr>`;
}

/** A skin's picture: the first idle frame of its camp figure (the class's own if the skin's isn't in yet). */
function skinPicture(k: ShopSkin): string {
  const art = artInfo(`${k.id}_${k.classId}_medium_camp`) ?? artInfo(`${k.classId}_medium_camp`);
  if (!art) return '';
  const { cell } = art.json;
  return `<span class="skin-pic" style="width:${cell}px;height:${cell}px;background-image:url('${art.url}')"></span>`;
}

function skinCard(k: ShopSkin): string {
  const action = k.worn
    ? `<button data-action="shop-skin-off" data-class="${esc(k.classId)}">Take off</button>`
    : k.owned
      ? `<button data-action="shop-skin-wear" data-id="${esc(k.id)}" data-class="${esc(k.classId)}">Wear</button>`
      : `<button data-action="shop-skin-buy" data-id="${esc(k.id)}" ${k.price > shop.ash ? 'disabled' : ''}>Buy · ${k.price} Ash</button>`;
  return `<div class="skin-card ${k.worn ? 'worn' : ''}">${skinPicture(k)}<div><b>${esc(k.name)}</b><div class="muted small">${esc(CLASSES[k.classId]?.name ?? k.classId)}${k.worn ? ' · worn' : k.owned ? ' · owned' : ''}</div>${action}</div></div>`;
}

export function shopHtml(): string {
  return `<div class="screen title-screen online-screen"><div class="title-block boards shop">
    <h1 class="logo small-logo">THE ASH SHOP</h1>
    <p>You have <b class="gold">${shop.ash} Ash</b>. Titles are for show only: they appear after your name on the leaderboards and to players who challenge your Kings, like <i>Mira, the Ashen</i>.</p>
    ${shop.skins.length ? `<h3 class="shop-head">Skins</h3><p class="muted small">A new look for a class, worn from your next run with it, and by the Kings you crown with it.</p><div class="skin-grid">${shop.skins.map(skinCard).join('')}</div><h3 class="shop-head">Titles</h3>` : ''}
    <div class="board-list">${shop.loading ? '<p class="muted">Opening the shop…</p>' : `<table class="board">${shop.titles.map(row).join('')}</table>`}</div>
    <p class="muted small">Ash comes from every online run (more the further you get), crowning a King, and tribute when your Kings hold the throne. Armour dyes and other looks come later.</p>
    <div class="acc-row acc-foot"><button data-action="shop-back">Back</button></div>
  </div></div>`;
}

/** Returns false when the click was not the shop's. */
export async function onShopAction(action: string | undefined, target: HTMLElement, render: () => void): Promise<boolean> {
  const id = target.closest<HTMLElement>('[data-action]')?.dataset.id ?? '';
  switch (action) {
    case 'shop-buy':
      try {
        await api('POST', '/shop/buy', { id });
        toast('Bought, and you are wearing it', 'good');
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That did not work', 'error');
      }
      await load(render);
      return true;
    case 'shop-wear':
      try {
        await api('POST', '/shop/wear', { id: id || null });
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That did not work', 'error');
      }
      await load(render);
      return true;
    case 'shop-skin-buy':
      try {
        await api('POST', '/shop/buy-skin', { id });
        toast('Bought: you\'ll wear it from your next run with that class', 'good');
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That did not work', 'error');
      }
      await load(render);
      return true;
    case 'shop-skin-wear':
    case 'shop-skin-off': {
      const classId = target.closest<HTMLElement>('[data-action]')?.dataset.class ?? '';
      try {
        await api('POST', '/shop/wear-skin', { classId, id: action === 'shop-skin-wear' ? id : null });
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That did not work', 'error');
      }
      await load(render);
      return true;
    }
    case 'shop-back':
      shop.open = false;
      render();
      return true;
    default:
      return false;
  }
}
