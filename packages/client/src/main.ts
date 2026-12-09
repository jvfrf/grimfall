/**
 * Grimfall in the browser: the offline game. Picks the screen from where the run
 * is (starter chests, loot, camp, a fight, the end) and wires input to the core.
 * The dev fight viewer lives separately in viewer.html.
 */
import { loadSprites } from './sprites';
import { initAudio, play } from './audio';
import { afterRender } from './game/sounds';
import { volumes } from './game/screens/sound';
import { initInventoryInput, releaseHeld } from './game/inventory';
import { nav } from './game/nav';
import { campHtml, onCampClick } from './game/screens/camp';
import { chestsHtml, onChestsClick } from './game/screens/chests';
import { endHtml, onEndClick } from './game/screens/end';
import { fightHtml, mountArena, onFightClick } from './game/screens/fight';
import { onBarClick, openMenu, togglePanel } from './game/screens/hud';
import { classPickHtml, onMenuClick, titleHtml } from './game/screens/menus';
import { onOnlineClick, onlineHtml, openOnline, onOnlineChange, reset } from './game/screens/account';
import { online } from './game/online';
import { modal, toast } from './game/ui';
import { onLeftPanelClick } from './game/screens/panels';
import { onSkillsClick } from './game/screens/skills';
import { store } from './game/store';
import { hideTooltip, screenRoot } from './game/ui';
import { hall, mountReplay } from './game/screens/kinghall';

function screenHtml(): string {
  const run = store.run;
  if (nav.view === 'online') return onlineHtml();
  if (nav.view === 'title' || !run) return nav.view === 'classPick' ? classPickHtml() : titleHtml();
  if (nav.view === 'classPick') return classPickHtml();
  if (nav.view === 'fight' && nav.fight) return fightHtml(run);
  if (run.phase === 'ended') return endHtml(run);
  if (run.phase === 'starter' || run.phase === 'loot' || nav.reveal) return chestsHtml(run);
  return campHtml(run);
}

function render(): void {
  releaseHeld();
  hideTooltip();
  // Keep panels' scroll positions across redraws.
  const scrolls = Array.from(screenRoot.querySelectorAll('.panel-body'), (el) => el.scrollTop);
  screenRoot.innerHTML = screenHtml();
  screenRoot.querySelectorAll('.panel-body').forEach((el, i) => (el.scrollTop = scrolls[i] ?? 0));
  if (nav.view === 'fight' && nav.fight) void mountArena();
  if (nav.view === 'online' && hall.replay) void mountReplay(render);
  afterRender();
}

nav.render = render;
store.subscribe(render);

/** True on the screens of a run in progress where the panels and bar are up. */
function inTown(): boolean {
  const run = store.run;
  return nav.view === 'run' && !!run && run.phase !== 'ended';
}

screenRoot.addEventListener('change', (e) => {
  if (nav.view === 'online') void onOnlineChange(e.target as HTMLElement);
});

screenRoot.addEventListener('click', (e) => {
  void (async () => {
    const target = e.target as HTMLElement;
    if (nav.view === 'online') {
      await onOnlineClick(target);
      return;
    }
    if (nav.view === 'title' || nav.view === 'classPick' || !store.run) {
      await onMenuClick(target);
      return;
    }
    const run = store.run;
    if (nav.view === 'fight') {
      onFightClick(run, target);
      return;
    }
    if (run.phase === 'ended') {
      onEndClick(target);
      return;
    }
    if (target.closest('.skills-panel') && onSkillsClick(run, target)) return;
    if (await onBarClick(target)) return;
    if (target.closest('.left-panel') && (await onLeftPanelClick(run, target))) return;
    if (run.phase === 'starter' || run.phase === 'loot' || nav.reveal) onChestsClick(run, target);
    else await onCampClick(run, target);
  })();
});

const KEYS: Record<string, string> = { c: 'character', i: 'inventory', b: 'inventory', s: 'skills', t: 'skills', w: 'road', k: 'codex' };

document.addEventListener('keydown', (e) => {
  const modalOpen = !(document.getElementById('modal')?.hidden ?? true);
  if (modalOpen || (e.target as HTMLElement).closest('input, select, textarea') || e.ctrlKey || e.metaKey || e.altKey) return;
  if (!inTown()) return;
  if (document.querySelector('.ghost-holder')) return; // Esc puts a carried item back first
  if (e.key === 'Escape') {
    void openMenu();
    return;
  }
  const panel = KEYS[e.key.toLowerCase()];
  if (!panel) return;
  // The waypoint, Codex and NPC windows belong to camp, not the chest screen.
  if ((panel === 'road' || panel === 'codex') && store.run?.phase !== 'camp') return;
  e.preventDefault();
  void togglePanel(panel);
});

// ---------- the online game's status line and its answers from the server ----------

const netStatus = document.createElement('div');
netStatus.className = 'net-status';
netStatus.hidden = true;
document.body.append(netStatus);

online.onChange = () => {
  const text = online.waking ? 'Waking the server: it sleeps when nobody plays, so this can take up to a minute…' : online.trouble;
  netStatus.textContent = text;
  netStatus.hidden = !text;
  if (nav.view === 'online') render();
};

online.onResync = (state) => {
  // The server's copy of the run is the one that counts.
  store.run = state;
  nav.reveal = null;
  if (nav.view !== 'fight') nav.view = 'run';
  toast('Your game was out of step with the server; it now shows the server\'s copy', 'info');
  render();
};

online.onFatal = (message) => {
  void modal('Online run stopped', `<p>${message.replace(/[<>&]/g, '')}</p><p class="muted">Your run is safe on the server up to your last confirmed move.</p>`, [{ label: 'OK', value: '', primary: true }]).then(() => {
    store.leaveToTitle();
    nav.go('title');
  });
};

// Development builds only: the store and the online queue, for checking from the browser console.
if (import.meta.env.DEV) (window as unknown as Record<string, unknown>).grimfall = { store, online, nav };

initInventoryInput();
initAudio(volumes());
// A soft tap for every button and link.
screenRoot.addEventListener('pointerdown', (e) => {
  if ((e.target as HTMLElement).closest('button, a, [data-action], [data-panel]')) play('ui.click');
}, true);
render();
// Start fetching the arena art while the player is on the menus, so the first fight doesn't wait for it.
setTimeout(() => void loadSprites(), 1500);
// Back from a password-reset email: choose a new password.
const params = new URLSearchParams(window.location.search);
if (__ONLINE__ && params.get('reset') === '1') {
  reset.token = params.get('token') ?? '';
  reset.invalid = !reset.token;
  history.replaceState(null, '', window.location.pathname);
  void openOnline();
}
// Back from a sign-in at Google, Discord or an emailed link: straight to the online screen.
else if (__ONLINE__ && window.location.hash === '#online') {
  history.replaceState(null, '', window.location.pathname);
  void openOnline();
}
