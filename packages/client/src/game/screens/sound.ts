/** The sound settings: master, music, effects and voice volume, and mute (kept with the other settings). */
import { DEFAULT_VOLUMES, play, setVolumes, type Volumes } from '../../audio';
import { store } from '../store';
import { modal } from '../ui';

export function volumes(): Volumes {
  return { ...DEFAULT_VOLUMES, ...(store.settings.audio ?? {}) };
}

const SLIDERS: [keyof Omit<Volumes, 'muted'>, string][] = [
  ['master', 'Master'],
  ['music', 'Music'],
  ['sfx', 'Effects'],
  ['voice', 'Voices'],
];

export function soundHtml(): string {
  const v = volumes();
  return `<div class="sound-settings">
    ${SLIDERS.map(([key, label]) => `<label class="sound-row"><span>${label}</span><input type="range" min="0" max="100" step="5" value="${Math.round(v[key] * 100)}" data-volume="${key}" /><span class="sound-val" id="vol-${key}">${Math.round(v[key] * 100)}</span></label>`).join('')}
    <label class="sound-row"><span>Mute all</span><input type="checkbox" data-volume="muted" ${v.muted ? 'checked' : ''} /></label>
  </div>`;
}

export async function openSoundSettings(): Promise<void> {
  await modal('Sound', soundHtml(), [{ label: 'Done', value: '', primary: true }]);
}

// The sliders work wherever they are drawn (the menu, the title screen's Sound window).
if (typeof document !== 'undefined') {
  document.addEventListener('input', (e) => {
    const el = e.target as HTMLInputElement;
    const key = el.dataset?.volume as keyof Volumes | undefined;
    if (!key) return;
    const v = volumes();
    if (key === 'muted') v.muted = el.checked;
    else {
      v[key] = Number(el.value) / 100;
      const label = document.getElementById(`vol-${key}`);
      if (label) label.textContent = el.value;
    }
    store.settings.audio = v;
    store.saveSettings();
    setVolumes(v);
  });
  // A sample when a slider is let go, so the level can be judged.
  document.addEventListener('change', (e) => {
    const key = (e.target as HTMLElement).dataset?.volume;
    if (key === 'sfx' || key === 'master') play('ui.click', { always: true });
    if (key === 'voice') play('voice.narrator.run_start', { always: true });
  });
}
