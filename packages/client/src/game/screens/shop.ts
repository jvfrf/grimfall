/**
 * The Ash shop (online): cosmetic titles bought with Ash earned in play, and the titles earned by
 * season placement. One is worn at a time; it shows beside your name on the boards and to challengers.
 */
import { esc } from '../format';
import { api } from '../online';
import { toast } from '../ui';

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
};

async function load(render: () => void): Promise<void> {
  shop.loading = true;
  render();
  try {
    const res = await api<{ ash: number; worn: string | null; titles: ShopTitle[] }>('GET', '/shop');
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

export function shopHtml(): string {
  return `<div class="screen title-screen online-screen"><div class="title-block boards shop">
    <h1 class="logo small-logo">THE ASH SHOP</h1>
    <p>You have <b class="gold">${shop.ash} Ash</b>. Titles are for show only: they appear after your name on the leaderboards and to players who challenge your Kings, like <i>Mira, the Ashen</i>.</p>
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
    case 'shop-back':
      shop.open = false;
      render();
      return true;
    default:
      return false;
  }
}
