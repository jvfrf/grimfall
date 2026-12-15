/**
 * The online screen: sign in (guest, email and password, magic link, Google,
 * Discord), unlock the online game with a key code, and start or continue an
 * online run. The free offline game never needs any of it.
 */
import { CLASSES, COSMETICS, SKINS, cycleOf, loadRun, type RunState } from '@grimfall/core';
import { ashMarkStyle, bannerSvg, cosmeticCss, fireScene } from '../../cosmetics';
import { esc } from '../format';
import { nav } from '../nav';
import {
  api,
  ApiError,
  type DailyInfo,
  type Me,
  dailyInfo,
  changePassword,
  requestPasswordReset,
  resetPassword,
  currentRun,
  enterRun,
  loadConfig,
  online,
  redeemKey,
  refreshMe,
  sendMagicLink,
  signIn,
  signInGuest,
  signInWith,
  signOut,
  signUp,
  type RunView,
} from '../online';
import { store } from '../store';
import { confirm, toast } from '../ui';
import { hall, hallHtml, onHallClick, openHall } from './kinghall';
import { boards, boardsHtml, onBoardsAction, openBoards } from './boards';
import { accent, heroFigure, lookPreview, onShopAction, openShop, shop, shopHtml } from './shop';
import { admin, adminHtml, onAdminAction, openAdmin } from './admin';

/** The terms and privacy policy, served with the web build. */
const LEGAL = '/legal/';

const view = {
  loading: false,
  error: '',
  current: null as RunView | null,
  daily: null as DailyInfo | null,
  season: null as SeasonInfo | null,
};

interface SeasonInfo {
  number: number;
  endsAt: string;
  twist: { name: string; text: string } | null;
}

/** The season, its end, and its twist (bible §3). */
/** Opens the online screen and fetches who is signed in. */
export async function openOnline(): Promise<void> {
  nav.go('online');
  await refresh();
}

async function refresh(): Promise<void> {
  view.loading = true;
  view.error = '';
  nav.render();
  try {
    if (!online.config) await loadConfig();
    const me = await refreshMe();
    view.current = me?.ownsOnline ? await currentRun() : null;
    view.daily = me?.ownsOnline ? await dailyInfo() : null;
    view.season = await api<SeasonInfo>('GET', '/season').catch(() => null);
  } catch (err) {
    view.error = err instanceof ApiError && err.status >= 500 ? 'The server is having trouble. Try again in a minute.' : 'Can\'t reach the server. Check your connection and try again.';
  } finally {
    view.loading = false;
    if (nav.view === 'online') nav.render();
  }
}

/** The eye icons for the show/hide password button (open: shown; struck through: hidden). */
const EYE = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M1.5 12S5.5 4.5 12 4.5 22.5 12 22.5 12 18.5 19.5 12 19.5 1.5 12 1.5 12Z" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="3.2" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>';
const EYE_OFF = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M1.5 12S5.5 4.5 12 4.5 22.5 12 22.5 12 18.5 19.5 12 19.5 1.5 12 1.5 12Z" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="3.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M3 3l18 18" stroke="currentColor" stroke-width="1.8"/></svg>';

/** A password box with an eye button that shows or hides what was typed. */
function passwordInput(id: string, placeholder: string, autocomplete: string): string {
  return `<span class="pw-wrap"><input id="${id}" type="password" placeholder="${esc(placeholder)}" autocomplete="${autocomplete}" />` +
    `<button type="button" class="pw-eye" data-pw-toggle="${id}" aria-label="Show password" aria-pressed="false" title="Show password">${EYE}</button></span>`;
}

// The eye buttons work on their own, wherever a password box is drawn.
if (typeof document !== 'undefined') {
  document.addEventListener('click', (e) => {
    const btn = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-pw-toggle]');
    if (!btn) return;
    e.preventDefault();
    e.stopPropagation();
    const input = document.getElementById(btn.dataset.pwToggle ?? '') as HTMLInputElement | null;
    if (!input) return;
    const show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    btn.innerHTML = show ? EYE_OFF : EYE;
    const label = show ? 'Hide password' : 'Show password';
    btn.setAttribute('aria-label', label);
    btn.title = label;
    btn.setAttribute('aria-pressed', String(show));
    input.focus();
    const end = input.value.length;
    input.setSelectionRange(end, end);
  }, true);
}

function socialButtons(): string {
  const s = online.config?.signIn;
  return [
    s?.google ? '<button data-action="acc-google">Continue with Google</button>' : '',
    s?.discord ? '<button data-action="acc-discord">Continue with Discord</button>' : '',
  ].join('');
}

function passwordForm(signUpOnly: boolean): string {
  const magic = online.config?.signIn.magicLink;
  return `<div class="acc-form">
    ${signUpOnly ? '<input id="acc-name" type="text" placeholder="Display name" maxlength="32" autocomplete="nickname" />' : ''}
    <input id="acc-email" type="email" placeholder="Email" autocomplete="email" />
    ${passwordInput('acc-pass', 'Password (8 or more characters)', signUpOnly ? 'new-password' : 'current-password')}
    <div class="acc-row">
      ${signUpOnly ? '' : '<button data-action="acc-sign-in">Sign in</button>'}
      <button data-action="acc-sign-up">${signUpOnly ? 'Save my account' : 'Create account'}</button>
      ${magic ? '<button data-action="acc-magic">Email me a sign-in link</button>' : ''}
    </div>
    ${!signUpOnly && online.config?.signIn.passwordReset ? '<p class="small"><a href="#" data-action="acc-forgot">Forgot your password?</a></p>' : ''}
  </div>`;
}

/** Back from a password-reset email (?reset=1&token=…): choose a new password. */
export const reset = { token: '', invalid: false };

function resetHtml(): string {
  if (reset.invalid) {
    return `<div class="screen title-screen online-screen"><div class="title-block">
      <h1 class="logo small-logo">GRIMFALL ONLINE</h1>
      <p class="warn">That reset link has expired or was already used. Ask for a new one from the sign-in screen.</p>
      <div class="acc-row acc-foot"><button data-action="acc-reset-done">Back</button></div></div></div>`;
  }
  return `<div class="screen title-screen online-screen"><div class="title-block">
    <h1 class="logo small-logo">GRIMFALL ONLINE</h1>
    <p>Choose a new password for your account.</p>
    <div class="acc-form">
      ${passwordInput('acc-new-pass', 'New password (8 or more characters)', 'new-password')}
      ${passwordInput('acc-new-pass2', 'The new password again', 'new-password')}
      <div class="acc-row"><button class="primary" data-action="acc-reset-save">Set my new password</button></div>
    </div>
    <div class="acc-row acc-foot"><button data-action="acc-reset-done">Cancel</button></div>
  </div></div>`;
}

function changePasswordHtml(): string {
  return `<details class="acc-box small"><summary>Change my password</summary>
    <div class="acc-form">
      ${passwordInput('acc-cur-pass', 'Current password', 'current-password')}
      ${passwordInput('acc-chg-pass', 'New password (8 or more characters)', 'new-password')}
      <div class="acc-row"><button data-action="acc-change-pass">Change it</button></div>
    </div></details>`;
}

export function onlineHtml(): string {
  if (reset.token || reset.invalid) return resetHtml();
  if (hall.open) return hallHtml();
  if (boards.open) return boardsHtml();
  if (shop.open) return shopHtml();
  if (admin.open) return adminHtml();
  const me = online.me;
  let body: string;
  if (view.loading && !me) {
    body = `<p class="muted">${online.waking ? 'Waking the server. It sleeps when nobody plays, so this can take up to a minute…' : 'Connecting…'}</p>`;
  } else if (view.error) {
    body = `<p class="warn">${esc(view.error)}</p><div class="menu"><button class="primary" data-action="acc-retry">Try again</button></div>`;
  } else if (!me) {
    body = `<p>Sign in to play online. Your purchase, Codex and runs are kept on your account, on any device.</p>
      <div class="menu">
        <button class="primary" data-action="acc-guest">Play as a guest</button>
        ${socialButtons()}
      </div>
      ${passwordForm(false)}`;
  } else {
    const who = me.user.guest ? 'a guest' : esc(me.user.name || me.user.email || 'you');
    const keep = me.user.guest
      ? `<div class="acc-box"><p class="warn small">A guest account lives only in this browser: clearing its data loses it. Save it with a login to keep everything:</p>${socialButtons()}${passwordForm(true)}</div>`
      : '';
    const unlock = me.ownsOnline
      ? ''
      : `<div class="acc-box">
          <p>Grimfall Online is a one-time purchase (early access) that unlocks, on your account and any device: the King's Throne with real players' builds and your own Kings defending it while you're away, seasons and leaderboards, Hardcore, the Daily Run, and Renown, Fortune, Ash and the Ash shop. Everything added during early access comes at no extra cost. Enter your key code:</p>
          <div class="acc-row"><input id="acc-key" type="text" placeholder="GRIM-XXXX-XXXX-XXXX" autocomplete="off" spellcheck="false" /><button class="primary" data-action="acc-redeem">Unlock</button></div>
          ${online.config?.buyUrl ? `<p class="small"><a href="${esc(online.config.buyUrl)}" target="_blank" rel="noopener">Buy Grimfall online on itch.io</a>: your key code comes with it.</p>` : ''}
        </div>`;
    const cur = view.current ? loadRun(view.current.state) : null;
    if (me.ownsOnline) return dashboardHtml(me, cur, keep);
    const data = dataLinks(me);
    body = `<p>Signed in as ${who}.</p>${unlock}${keep}${me.user.guest || !me.user.email ? '' : changePasswordHtml()}${data}`;
  }
  return `<div class="screen title-screen online-screen">
    <div class="title-block">
      <h1 class="logo small-logo">GRIMFALL ONLINE</h1>
      ${body}
      <p class="small muted legal-links">By playing online you agree to the <a href="${LEGAL}terms.html" target="_blank" rel="noopener">Terms of Use</a>. See the <a href="${LEGAL}privacy.html" target="_blank" rel="noopener">Privacy Policy</a> for what is kept and why.</p>
      <div class="acc-row acc-foot">
        <button data-action="acc-back">Back</button>
        ${me ? '<button data-action="acc-sign-out">Sign out</button>' : ''}
      </div>
    </div>
  </div>`;
}

function dataLinks(me: Me): string {
  return `<p class="small muted acc-data">Your data: <a href="#" data-action="acc-export">Download my data</a> · <a href="#" data-action="acc-delete">Delete my account</a>${me.admin ? ' · <a href="#" data-action="acc-admin">Admin</a>' : ''} · account id <span class="selectable">${esc(me.user.id)}</span></p>`;
}

const plural = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`;

/**
 * The online screen for players who own online: a header (who you are, Renown, Ash), then three
 * columns: the road (your run and the Daily Run), the throne (your Kings, the season, leaderboards),
 * and the Ash shop; the account's own settings fold into the footer.
 */
function dashboardHtml(me: Me, cur: RunState | null, keep: string): string {
  const name = esc(me.user.name || (me.user.guest ? 'Guest' : me.user.email || 'You'));
  const title = me.title ? (/^of\b/i.test(me.title) ? ` ${esc(me.title)}` : `, ${esc(me.title)}`) : '';
  const r = me.renown;
  const renown = r
    ? `<div class="dash-renown"><div><b>Renown ${r.level}</b> <span class="muted small">${r.xp}/${r.next}</span></div><span class="renown-bar"><span style="width:${Math.round((r.xp / r.next) * 100)}%"></span></span>
        <div class="muted small">${r.fortune ? `Fortune: sparkling chests ${Math.round(r.fortune * 100)}% likelier` : 'Fortune starts at Renown 5'}</div></div>`
    : '';
  const header = `<header class="dash-top">
      <h1 class="logo small-logo">GRIMFALL ONLINE</h1>
      <div class="dash-who"><div class="dash-name">${bannerSvg(me.cosmetics?.banner, 20)}${name}<span class="gold">${title}</span></div>
        <div class="muted small">${me.user.guest ? 'Guest account' : me.anonymous ? 'Shown to others as "Anonymous King"' : 'Signed in'}</div></div>
      ${renown}
      <button class="ash-purse" data-action="acc-shop" title="Ash: earned online, spent in the Ash shop"><span class="ash-mark" style="${ashMarkStyle()}"></span><b>${me.stats.ash}</b><span class="small">Ash</span></button>
    </header>`;

  const tile = (n: number | string, label: string): string => `<div class="dash-stat"><b>${n}</b><span>${label}</span></div>`;
  const play = `<section class="dash-card dash-play">
      <h3>The road</h3>
      <div class="dash-buttons">
        ${cur ? `<button class="primary big" data-action="acc-continue">Continue online run<span class="small muted">${esc(CLASSES[cur.classId]?.name ?? cur.classId)} · Round ${cur.round} (cycle ${cycleOf(cur.round)}) · Level ${cur.level}${cur.hardcore ? ' · Hardcore' : ''}</span></button>` : ''}
        ${me.hardcoreOpen
          ? `<button class="${cur ? '' : 'primary '}big" data-action="acc-new" data-hardcore="1"><span class="tt-red">New Hardcore run</span><span class="small muted">One soul stone, richer chests, its own throne, twice the Ash</span></button>
        <button class="big" data-action="acc-new">New normal run</button>`
          : `<button class="${cur ? '' : 'primary '}big" data-action="acc-new">New online run</button>`}
      </div>
      ${campStage(me, cur)}
      <div class="dash-stats">${tile(me.stats.runs, 'runs')}${tile(me.stats.crowns, me.stats.crowns === 1 ? 'crown' : 'crowns')}${tile(me.stats.bestRound || '–', 'best round')}${tile(me.stats.codex, 'runewords')}</div>
      ${dailyCard(view.daily)}
    </section>`;

  const news = me.news && (me.news.defended || me.news.fell) ? `<div class="dash-news">${newsText(me.news)}</div>` : '';
  const throne = `<section class="dash-card dash-throne ${news ? 'has-news' : ''}">
      <h3>Your Kings</h3>
      <div class="dash-big"><b>${me.stats.reigning}</b> ${me.stats.reigning === 1 ? 'King' : 'Kings'} on the throne</div>
      ${news || `<p class="muted small">${me.stats.reigning ? 'They defend it while you\'re away, and pay you tribute in Ash each time they hold.' : 'Crown a King in an online run and it defends the throne while you\'re away.'}</p>`}
      <div class="dash-row"><button data-action="acc-hall">King hall</button>
      <label class="small muted"><input type="checkbox" data-action="acc-anon" ${me.anonymous ? 'checked' : ''} /> Play as "Anonymous King"</label></div>
    </section>`;

  const s = view.season;
  const days = s ? Math.max(0, Math.ceil((new Date(s.endsAt).getTime() - Date.now()) / 86400000)) : 0;
  const ends = s ? new Date(s.endsAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long' }) : '';
  const boardBtn = (board: string, label: string): string => `<button class="mini" data-action="acc-boards" data-board="${board}">${label}</button>`;
  const season = `<section class="dash-card dash-season">
      <h3>${s ? `Season ${s.number}` : 'The season'}</h3>
      ${s ? `<p class="small">${plural(days, 'day')} left · ends ${esc(ends)}</p>${s.twist ? `<p class="small"><span class="gold">${esc(s.twist.name)}</span>: ${esc(s.twist.text)}</p>` : ''}` : '<p class="muted small">Season news is out of reach right now.</p>'}
      <div class="dash-sub">Leaderboards</div>
      <div class="dash-boards">${boardBtn('round', 'Furthest round')}${boardBtn('crowns', 'Most crowns')}${boardBtn('reign', 'Longest reign')}${boardBtn('rating', 'Reign rating')}</div>
    </section>`;

  const store = `<section class="dash-card dash-shop">
      <h3>The Ash shop</h3>
      <div class="dash-shop-figs">${shopFigures()}</div>
      <div class="dash-looks">${['banner_crown', 'chest_gilded', 'fire_witch', 'banner_moon'].filter((id) => COSMETICS[id]).map((id) => `<span>${lookPreview({ id, kind: COSMETICS[id]!.kind as 'dye' })}</span>`).join('')}</div>
      <p class="small">${plural(Object.keys(SKINS).length, 'skin')}, armour dyes, camp fires, chests, banners and titles. Looks only.</p>
      ${wornLooks(me)}
      <div class="dash-buttons"><button class="primary" data-action="acc-shop">Open the shop</button></div>
      <p class="muted small dash-earn">Earn Ash: 3 per round a run reaches · 75 per crown · tribute from your Kings · Hardcore pays double</p>
    </section>`;

  const account = `<details class="dash-account"><summary>Account</summary><div class="dash-account-panel">
      ${me.user.guest ? '' : `<p class="small">Signed in as ${esc(me.user.name || me.user.email || 'you')}.</p>`}
      ${me.user.guest || !me.user.email ? '' : changePasswordHtml()}
      ${dataLinks(me)}
    </div></details>`;

  return `<div class="screen online-screen dash">
    ${header}
    ${keep ? `<details class="dash-keep"><summary><span class="warn small">A guest account lives only in this browser: clearing its data loses it.</span><span class="button">Save my account</span></summary>
      <div class="dash-keep-panel"><p class="small">Save it with a login to keep everything, on any device:</p>${socialButtons()}${passwordForm(true)}</div></details>` : ''}
    <div class="dash-grid">${play}${throne}${season}${store}</div>
    <footer class="dash-foot">
      ${account}
      <span class="small muted">By playing online you agree to the <a href="${LEGAL}terms.html" target="_blank" rel="noopener">Terms of Use</a> · <a href="${LEGAL}privacy.html" target="_blank" rel="noopener">Privacy Policy</a></span>
      <span class="dash-foot-buttons"><button data-action="acc-back">Back</button><button data-action="acc-sign-out">Sign out</button></span>
    </footer>
  </div>`;
}

/** Your hero by the camp fire, in the dye and fire you wear (the class of your run, or the Reaver). */
function campStage(me: Me, cur: RunState | null): string {
  const classId = cur?.classId ?? 'reaver';
  const dye = cosmeticCss(me.cosmetics?.dye);
  return `<div class="dash-camp">
      ${fireScene(me.cosmetics?.fire, 'big-ish')}
      ${heroFigure(classId, 1.7, { filter: dye, skin: cur?.skin, ...(cur ? { worn: Object.entries(cur.inventory.equipped).map(([slot, it]) => ({ slot, baseId: it?.baseId })) } : {}) })}
    </div>`;
}

/** Three skins as they'll look (dark shapes in their colours until their art is in). */
function shopFigures(): string {
  const picks = ['skin_012', 'skin_008', 'skin_017'].map((id) => [id, SKINS[id]] as const).filter(([, k]) => k);
  return picks
    .map(([id, k]) => (k!.forSale ? heroFigure(k!.class, 0.85, { skin: id }) : heroFigure(k!.class, 0.85, { filter: `brightness(0) drop-shadow(0 0 3px ${accent(k!.palette ?? [])})` })))
    .join('');
}

/** What they wear from the shop, small. */
function wornLooks(me: Me): string {
  const worn = Object.values(me.cosmetics ?? {}).filter((id) => COSMETICS[id]);
  if (!worn.length) return '';
  return `<p class="small muted">In use: ${worn.map((id) => `<span class="bone">${esc(COSMETICS[id]!.name)}</span>`).join(', ')}</p>`;
}

/** The Daily Run inside the road card. */
function dailyCard(d: DailyInfo | null): string {
  if (!d) return '';
  const board = '<a href="#" data-action="acc-daily-board">Today\'s board</a>';
  let inner: string;
  if (d.run) {
    const r = loadRun(d.run.state);
    inner = `<p class="small">Today's run is under way: ${esc(CLASSES[r.classId]?.name ?? r.classId)}, round ${r.round}.</p><div class="dash-row"><button data-action="acc-daily-continue">Continue the Daily Run</button>${board}</div>`;
  } else if (d.result) {
    inner = `<p class="small">Today: ${esc(CLASSES[d.result.classId]?.name ?? d.result.classId)}, reached round ${d.result.round}. The next one starts at midnight UTC.</p><div class="dash-row">${board}</div>`;
  } else {
    inner = `<p class="small muted">One try a day on the same seed as everyone. It earns Ash and leaves your run alone.</p><div class="dash-row"><button data-action="acc-daily">Play today's Daily Run</button>${board}</div>`;
  }
  return `<div class="dash-daily"><div class="dash-sub">Daily Run</div>${inner}</div>`;
}

/** The login summary (bible §5), as a sentence. */
function newsText(news: { defended: number; fell: number; ash: number; dethroned: number }): string {
  const times = (n: number, one: string, many: string): string => (n === 1 ? one : `${many.replace('#', String(n))}`);
  const parts = [
    news.defended ? `defended ${times(news.defended, 'once', '# times')}` : '',
    news.fell ? `fell ${times(news.fell, 'once', news.fell === 2 ? 'twice' : '# times')}` : '',
  ].filter(Boolean);
  const ash = news.ash ? `, and earned <span class="gold">${news.ash} Ash</span>` : '';
  const lost = news.dethroned ? ` ${news.dethroned === 1 ? 'One King was' : `${news.dethroned} Kings were`} dethroned and retired to your King hall.` : '';
  return `While you were away, your Kings ${parts.join(' and ')}${ash}.${lost}`;
}

function field(id: string): string {
  return (document.getElementById(id) as HTMLInputElement | null)?.value.trim() ?? '';
}

/** Runs a call, showing its error as a message instead of failing silently. */
async function attempt(fn: () => Promise<unknown>, done?: string): Promise<boolean> {
  try {
    await fn();
    if (done) toast(done, 'good');
    return true;
  } catch (err) {
    toast(err instanceof Error ? err.message : 'That did not work', 'error');
    return false;
  }
}

export async function onOnlineClick(target: HTMLElement): Promise<boolean> {
  const action = target.closest<HTMLElement>('[data-action]')?.dataset.action;
  if (action === 'hall-back') {
    // Back from the hall: the news has been seen, so fetch the account afresh.
    hall.open = false;
    await refresh();
    return true;
  }
  if (await onHallClick(action, target, () => nav.render())) return true;
  // Dropdowns and checkboxes answer to onOnlineChange instead.
  if (target instanceof HTMLSelectElement || (target instanceof HTMLInputElement && target.type === 'checkbox')) return true;
  if (await onBoardsAction(action, target, () => nav.render())) return true;
  if (action === 'shop-back') {
    shop.open = false;
    await refresh();
    return true;
  }
  if (await onShopAction(action, target, () => nav.render())) return true;
  if (await onAdminAction(action, () => nav.render())) return true;
  switch (action) {
    case 'acc-admin':
      await openAdmin(() => nav.render());
      return true;
    case 'acc-export':
      try {
        const data = await api<unknown>('GET', '/me/export');
        const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = 'grimfall-my-data.json';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 10_000);
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That did not work', 'error');
      }
      return true;
    case 'acc-delete': {
      // The word typed in the dialog (the dialog empties itself when it closes, so keep it as it's typed).
      let typed = '';
      const onInput = (e: Event): void => {
        if ((e.target as HTMLElement).id === 'acc-delete-word') typed = (e.target as HTMLInputElement).value.trim();
      };
      document.addEventListener('input', onInput);
      const ok = await confirm(
        'Delete your account?',
        `<p>This deletes your account and everything on it for good: your purchase, runs, Kings, Ash, Renown, Codex and titles. It can't be undone.</p>
         <p>Type <b>DELETE</b> to confirm.</p><input id="acc-delete-word" type="text" autocomplete="off" />`,
        'Delete my account',
      );
      document.removeEventListener('input', onInput);
      if (!ok) return true;
      if (typed !== 'DELETE') {
        toast('Not deleted: type DELETE to confirm', 'error');
        return true;
      }
      if (await attempt(() => api('POST', '/me/delete', { confirm: 'DELETE' }), 'Your account has been deleted')) {
        if (store.onlineRun) store.leaveToTitle();
        online.me = null;
        await refresh();
      }
      return true;
    }
    case 'acc-shop':
      await openShop(() => nav.render(), (target.closest<HTMLElement>('[data-tab]')?.dataset.tab as 'skins' | 'looks' | 'titles' | undefined));
      return true;
    case 'acc-boards':
      await openBoards(() => nav.render(), target.closest<HTMLElement>('[data-board]')?.dataset.board as Parameters<typeof openBoards>[1]);
      return true;
    case 'acc-hall':
      await openHall(() => nav.render());
      return true;
    case 'acc-back':
      nav.go('title');
      return true;
    case 'acc-retry':
      await refresh();
      return true;
    case 'acc-guest':
      if (await attempt(signInGuest)) await refresh();
      return true;
    case 'acc-google':
    case 'acc-discord':
      await attempt(() => signInWith(action === 'acc-google' ? 'google' : 'discord'));
      return true;
    case 'acc-sign-in':
      if (await attempt(() => signIn(field('acc-email'), field('acc-pass')))) await refresh();
      return true;
    case 'acc-sign-up':
      if (await attempt(() => signUp(field('acc-name'), field('acc-email'), field('acc-pass')), 'Account saved')) await refresh();
      return true;
    case 'acc-forgot': {
      const email = field('acc-email');
      if (!email) {
        toast('Type your email first, then click "Forgot your password?"', 'error');
        return true;
      }
      await attempt(() => requestPasswordReset(email), 'If that email has an account, a reset link is on its way');
      return true;
    }
    case 'acc-reset-save': {
      const a = field('acc-new-pass'), b = field('acc-new-pass2');
      if (a.length < 8) toast('The password needs 8 or more characters', 'error');
      else if (a !== b) toast('The two passwords are different', 'error');
      else if (await attempt(() => resetPassword(reset.token, a), 'Password changed: sign in with it now')) {
        reset.token = '';
        await refresh();
      }
      return true;
    }
    case 'acc-reset-done':
      reset.token = '';
      reset.invalid = false;
      await refresh();
      return true;
    case 'acc-change-pass': {
      const cur = field('acc-cur-pass'), next = field('acc-chg-pass');
      if (next.length < 8) toast('The new password needs 8 or more characters', 'error');
      else await attempt(() => changePassword(cur, next), 'Password changed; your other devices are signed out');
      return true;
    }
    case 'acc-magic':
      await attempt(() => sendMagicLink(field('acc-email')), 'Check your email for the sign-in link');
      return true;
    case 'acc-redeem':
      if (await attempt(() => redeemKey(field('acc-key')), 'Unlocked: welcome to Grimfall online')) await refresh();
      return true;
    case 'acc-sign-out':
      if (await attempt(signOut)) {
        if (store.onlineRun) store.leaveToTitle();
        await refresh();
      }
      return true;
    case 'acc-continue':
      if (view.current) {
        try {
          store.enterOnline(enterRun(view.current));
          nav.go('run');
        } catch (err) {
          toast(err instanceof Error ? err.message : 'That run can\'t be continued', 'error');
        }
      }
      return true;
    case 'acc-daily':
      nav.onlinePick = true;
      nav.dailyPick = true;
      nav.hardcorePick = false;
      nav.go('classPick');
      return true;
    case 'acc-daily-continue':
      if (view.daily?.run) {
        try {
          store.enterOnline(enterRun(view.daily.run));
          nav.go('run');
        } catch (err) {
          toast(err instanceof Error ? err.message : 'That run can\'t be continued', 'error');
        }
      }
      return true;
    case 'acc-daily-board':
      await openBoards(() => nav.render(), 'daily');
      return true;
    case 'acc-new': {
      const hardcore = target.closest<HTMLElement>('[data-action]')?.dataset.hardcore === '1' && online.me?.hardcoreOpen === true;
      if (view.current && !(await confirm(hardcore ? 'Start a new Hardcore run?' : 'Start a new online run?', '<p>Your online run in progress will be abandoned.</p>', 'Abandon it'))) return true;
      nav.onlinePick = true;
      nav.dailyPick = false;
      nav.hardcorePick = hardcore;
      nav.go('classPick');
      return true;
    }
    default:
      return false;
  }
}

/** Dropdowns and checkboxes on the online screens. */
export async function onOnlineChange(target: HTMLElement): Promise<void> {
  const action = target.closest<HTMLElement>('[data-action]')?.dataset.action;
  if (action === 'acc-anon') {
    const on = (target as HTMLInputElement).checked;
    await attempt(() => api('POST', '/me/anonymous', { on }), on ? 'Other players now see you as "Anonymous King"' : 'Other players now see your name');
    await refreshMe();
    nav.render();
    return;
  }
  await onBoardsAction(action, target, () => nav.render());
}
