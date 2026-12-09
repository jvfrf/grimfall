/**
 * The online screen: sign in (guest, email and password, magic link, Google,
 * Discord), unlock the online game with a key code, and start or continue an
 * online run. The free offline game never needs any of it.
 */
import { CLASSES, cycleOf, loadRun } from '@grimfall/core';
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
import { onShopAction, openShop, shop, shopHtml } from './shop';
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
function seasonHtml(s: SeasonInfo | null): string {
  if (!s) return '';
  const ends = new Date(s.endsAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long' });
  return `<p class="small season-line"><b>Season ${s.number}</b> · ends ${esc(ends)}${s.twist ? ` · <span class="gold">${esc(s.twist.name)}</span>: ${esc(s.twist.text)}` : ''}</p>`;
}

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
    const play = me.ownsOnline
      ? `<div class="menu">
          ${cur ? `<button class="primary big" data-action="acc-continue">Continue online run<span class="small muted">${esc(CLASSES[cur.classId]?.name ?? cur.classId)} · Round ${cur.round} (cycle ${cycleOf(cur.round)}) · Level ${cur.level}</span></button>` : ''}
          <button class="${cur ? '' : 'primary '}big" data-action="acc-new">New online run</button>
        </div>
        <p class="muted small">${me.stats.runs} online run${me.stats.runs === 1 ? '' : 's'} · ${me.stats.crowns} crown${me.stats.crowns === 1 ? '' : 's'} · best round ${me.stats.bestRound || '–'} · ${me.stats.codex} runeword${me.stats.codex === 1 ? '' : 's'} in your Codex</p>
        ${seasonHtml(view.season)}
        ${dailyHtml(view.daily)}
        ${renownHtml(me)}
        <p class="small"><span class="gold">${me.stats.ash} Ash</span> · ${me.stats.reigning} King${me.stats.reigning === 1 ? '' : 's'} on the throne · <a href="#" data-action="acc-hall">King hall</a> · <a href="#" data-action="acc-boards">Leaderboards</a> · <a href="#" data-action="acc-shop">Ash shop</a></p>
        <label class="small muted"><input type="checkbox" data-action="acc-anon" ${me.anonymous ? 'checked' : ''} /> Appear as "Anonymous King" to other players</label>
        ${newsHtml(me.news)}`
      : '';
    const data = `<p class="small muted acc-data">Your data: <a href="#" data-action="acc-export">Download my data</a> · <a href="#" data-action="acc-delete">Delete my account</a>${me.admin ? ' · <a href="#" data-action="acc-admin">Admin</a>' : ''} · account id <span class="selectable">${esc(me.user.id)}</span></p>`;
    body = `<p>Signed in as ${who}.</p>${play}${unlock}${keep}${me.user.guest || !me.user.email ? '' : changePasswordHtml()}${data}`;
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

/** The Daily Run (bible §3): once a day, beside the main run. */
function dailyHtml(d: DailyInfo | null): string {
  if (!d) return '';
  const board = '<a href="#" data-action="acc-daily-board">Today\'s board</a>';
  if (d.run) {
    const r = loadRun(d.run.state);
    return `<div class="acc-box daily"><b class="gold">Daily Run</b> <button data-action="acc-daily-continue">Continue: ${esc(CLASSES[r.classId]?.name ?? r.classId)}, round ${r.round}</button> ${board}</div>`;
  }
  if (d.result) {
    return `<div class="acc-box daily"><b class="gold">Daily Run</b> <span class="small">Today: ${esc(CLASSES[d.result.classId]?.name ?? d.result.classId)}, reached round ${d.result.round}. The next one starts at midnight UTC.</span> ${board}</div>`;
  }
  return `<div class="acc-box daily"><b class="gold">Daily Run</b> <span class="small muted">One try today, on the same seed as everyone else; it earns Ash and doesn't touch your run in progress.</span>
    <button data-action="acc-daily">Play today's Daily Run</button> ${board}</div>`;
}

/** Renown (bible §3): the account level, its bar, and the Fortune it gives. */
function renownHtml(me: Me): string {
  const r = me.renown;
  if (!r) return '';
  const pct = Math.round((r.xp / r.next) * 100);
  const fortune = r.fortune
    ? `Fortune: sparkling chests ${Math.round(r.fortune * 100)}% likelier`
    : 'Fortune starts at Renown 5';
  return `<div class="renown"><b>Renown ${r.level}</b> <span class="renown-bar"><span style="width:${pct}%"></span></span>
    <span class="muted small">${r.xp}/${r.next} · ${fortune}</span></div>`;
}

/** The login summary (bible §5): "Your King defended 14 times, fell twice, and earned 320 Ash". */
function newsHtml(news: { defended: number; fell: number; ash: number; dethroned: number } | null): string {
  if (!news || (!news.defended && !news.fell)) return '';
  const times = (n: number, one: string, many: string): string => (n === 1 ? one : `${many.replace('#', String(n))}`);
  const parts = [
    news.defended ? `defended ${times(news.defended, 'once', '# times')}` : '',
    news.fell ? `fell ${times(news.fell, 'once', news.fell === 2 ? 'twice' : '# times')}` : '',
  ].filter(Boolean);
  const ash = news.ash ? `, and earned <span class="gold">${news.ash} Ash</span>` : '';
  const lost = news.dethroned ? ` ${news.dethroned === 1 ? 'One King was' : `${news.dethroned} Kings were`} dethroned and retired to your King hall.` : '';
  return `<div class="acc-box news"><p>While you were away, your Kings ${parts.join(' and ')}${ash}.${lost}</p><button data-action="acc-hall">Open the King hall</button></div>`;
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
      await openShop(() => nav.render());
      return true;
    case 'acc-boards':
      await openBoards(() => nav.render());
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
    case 'acc-new':
      if (view.current && !(await confirm('Start a new online run?', '<p>Your online run in progress will be abandoned.</p>', 'Abandon it'))) return true;
      nav.onlinePick = true;
      nav.dailyPick = false;
      nav.go('classPick');
      return true;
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
