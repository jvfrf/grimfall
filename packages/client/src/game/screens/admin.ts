/**
 * The admin page (online, ADMIN_USER_IDS only): numbers at a glance, runs the server had to correct,
 * and moderation: find a player, rename them, give them Ash or skins (for testing), retire a King, start the next
 * season early.
 */
import { SKINS } from '@grimfall/core';
import { esc } from '../format';
import { api, online } from '../online';
import { confirm, toast } from '../ui';

interface Stats {
  season: { number: number; endsAt: string; twist: { name: string } | null };
  twists: { id: string; name: string }[];
  players: Record<string, number>;
  runs: Record<string, number>;
  throne: Record<string, number>;
  keys: { batch: string; total: number; unused: number }[];
}

export const admin = {
  open: false,
  stats: null as Stats | null,
  flags: [] as Record<string, unknown>[],
  found: [] as Record<string, unknown>[],
};

async function load(render: () => void): Promise<void> {
  try {
    admin.stats = await api<Stats>('GET', '/admin/stats');
    admin.flags = (await api<{ runs: Record<string, unknown>[] }>('GET', '/admin/flags')).runs;
  } catch (err) {
    toast(err instanceof Error ? err.message : 'Can\'t load the admin page', 'error');
  }
  render();
}

export async function openAdmin(render: () => void): Promise<void> {
  admin.open = true;
  admin.found = [];
  await load(render);
}

const table = (obj: Record<string, number>): string =>
  Object.entries(obj).map(([k, v]) => `<tr><td class="muted">${esc(k.replace(/_/g, ' '))}</td><td>${esc(String(v))}</td></tr>`).join('');

const value = (id: string): string => (document.getElementById(id) as HTMLInputElement | HTMLSelectElement | null)?.value.trim() ?? '';

export function adminHtml(): string {
  const s = admin.stats;
  const body = !s
    ? '<p class="muted">Loading…</p>'
    : `<div class="admin-grid">
        <div class="acc-box"><b>Players</b><table>${table(s.players)}</table></div>
        <div class="acc-box"><b>Runs</b><table>${table(s.runs)}</table></div>
        <div class="acc-box"><b>Throne</b><table>${table(s.throne)}</table></div>
        <div class="acc-box"><b>Key codes</b><table>${s.keys.map((k) => `<tr><td class="muted">${esc(k.batch || '(no note)')}</td><td>${k.unused} of ${k.total} unused</td></tr>`).join('')}</table></div>
      </div>
      <div class="acc-box"><b>Season ${s.season.number}</b> · ends ${esc(new Date(s.season.endsAt).toLocaleDateString())} · ${esc(s.season.twist?.name ?? 'no twist')}
        <div class="acc-row"><select id="adm-twist"><option value="">Random twist</option>${s.twists.map((t) => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join('')}</select>
        <button data-action="adm-season">Start the next season now</button></div></div>
      <div class="acc-box"><b>Runs the server corrected</b> <span class="muted small">(its copy wins; many corrections on one player are worth a look)</span>
        <table class="board">${admin.flags.map((r) => `<tr><td>${esc(String(r.name ?? ''))}</td><td class="muted small">${esc(String(r.user_id))}</td><td>${esc(String(r.class_id))}</td><td>${esc(String(r.mismatches))}×</td><td>round ${esc(String(r.best_round))}</td><td class="muted small">${esc(String(r.status))}</td></tr>`).join('') || '<tr><td class="muted">None</td></tr>'}</table></div>
      <div class="acc-box"><b>Find a player</b>
        <div class="acc-row"><input id="adm-q" type="text" placeholder="Name, email or account id" /><button data-action="adm-find">Find</button></div>
        <table class="board">${admin.found.map((p) => `<tr><td>${esc(String(p.name ?? ''))}</td><td class="muted small">${esc(String(p.email ?? (p.guest ? 'guest' : '')))}</td><td class="muted small">${esc(String(p.id))}</td><td>${p.owns_online ? 'owner' : ''}</td><td>${esc(String(p.runs ?? 0))} runs</td></tr>`).join('')}</table>
        <div class="acc-row"><input id="adm-uid" type="text" placeholder="Account id" /><input id="adm-name" type="text" placeholder="New name" maxlength="32" /><button data-action="adm-rename">Rename</button></div>
        <div class="acc-row"><input id="adm-ash-uid" type="text" placeholder="Account id" value="${esc(online.me?.user.id ?? '')}" title="Your own account, unless you change it" /><input id="adm-ash" type="number" placeholder="Ash (minus takes away)" /><button data-action="adm-ash">Give Ash</button></div>
        <div class="acc-row"><input id="adm-skin-uid" type="text" placeholder="Account id" value="${esc(online.me?.user.id ?? '')}" title="Your own account, unless you change it" /><select id="adm-skin"><option value="all">Every skin</option>${Object.entries(SKINS).map(([id, k]) => `<option value="${esc(id)}">${esc(k.name)}</option>`).join('')}</select><button data-action="adm-skins">Give skins</button></div>
        <div class="acc-row"><input id="adm-king" type="text" placeholder="King id (from the King hall or a board)" /><button data-action="adm-retire">Retire this King</button></div>
      </div>`;
  return `<div class="screen title-screen online-screen"><div class="title-block boards admin">
    <h1 class="logo small-logo">ADMIN</h1>
    ${body}
    <div class="acc-row acc-foot"><button data-action="adm-refresh">Refresh</button><button data-action="adm-back">Back</button></div>
  </div></div>`;
}

async function call(path: string, body: unknown, done: string, render: () => void): Promise<void> {
  try {
    await api('POST', path, body);
    toast(done, 'good');
  } catch (err) {
    toast(err instanceof Error ? err.message : 'That did not work', 'error');
  }
  await load(render);
}

export async function onAdminAction(action: string | undefined, render: () => void): Promise<boolean> {
  switch (action) {
    case 'adm-refresh':
      await load(render);
      return true;
    case 'adm-back':
      admin.open = false;
      render();
      return true;
    case 'adm-find':
      try {
        admin.found = (await api<{ players: Record<string, unknown>[] }>('GET', `/admin/find?q=${encodeURIComponent(value('adm-q'))}`)).players;
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That did not work', 'error');
      }
      render();
      return true;
    case 'adm-rename':
      await call('/admin/rename', { userId: value('adm-uid'), name: value('adm-name') }, 'Renamed', render);
      return true;
    case 'adm-ash':
      await call('/admin/ash', { userId: value('adm-ash-uid'), amount: Number(value('adm-ash')) }, 'Ash given', render);
      return true;
    case 'adm-skins':
      await call('/admin/skins', { userId: value('adm-skin-uid'), skinId: value('adm-skin') }, 'Skins given: pick one in the Ash store', render);
      return true;
    case 'adm-retire':
      await call('/admin/retire', { kingId: value('adm-king') }, 'King retired', render);
      return true;
    case 'adm-season': {
      const twist = value('adm-twist');
      if (!(await confirm('Start the next season now?', '<p>Every reigning King retires, the throne and leaderboards start empty, and the top ten of this season get their titles. This can\'t be undone.</p>', 'Start it'))) return true;
      await call('/admin/season', { confirm: 'NEW SEASON', ...(twist ? { twist } : {}) }, 'A new season has begun', render);
      return true;
    }
    default:
      return false;
  }
}
