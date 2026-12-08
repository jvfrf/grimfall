/**
 * Shared UI pieces: the 1280×720 landscape frame scaled to fit any screen, the
 * tooltip, toasts and modal dialogs.
 */
import { esc } from './format';

export const FRAME_W = 1280;
export const FRAME_H = 720;

export const frame = document.getElementById('frame') as HTMLDivElement;
export const screenRoot = document.getElementById('screen') as HTMLDivElement;
const tooltipEl = document.getElementById('tooltip') as HTMLDivElement;
const toastEl = document.getElementById('toasts') as HTMLDivElement;
const modalEl = document.getElementById('modal') as HTMLDivElement;

let scale = 1;

/** Fits the frame to the window, letterboxed, keeping 16:9. */
export function fitFrame(): void {
  scale = Math.min(window.innerWidth / FRAME_W, window.innerHeight / FRAME_H);
  frame.style.transform = `translate(-50%, -50%) scale(${scale})`;
}
window.addEventListener('resize', fitFrame);
fitFrame();

/** Converts a pointer position to frame coordinates. */
export function toFrame(clientX: number, clientY: number): { x: number; y: number } {
  const rect = frame.getBoundingClientRect();
  return { x: (clientX - rect.left) / scale, y: (clientY - rect.top) / scale };
}

/** Converts a pointer position to coordinates inside an element (in frame pixels). */
export function toElement(el: Element, clientX: number, clientY: number): { x: number; y: number } {
  const rect = el.getBoundingClientRect();
  return { x: (clientX - rect.left) / scale, y: (clientY - rect.top) / scale };
}

// ---------- tooltip ----------

export function showTooltip(html: string, clientX: number, clientY: number): void {
  tooltipEl.innerHTML = html;
  tooltipEl.hidden = false;
  const { x, y } = toFrame(clientX, clientY);
  const w = tooltipEl.offsetWidth;
  const h = tooltipEl.offsetHeight;
  // Prefer above-right of the cursor; flip to stay inside the frame.
  let left = x + 16;
  let top = y - h - 12;
  if (left + w > FRAME_W - 4) left = x - w - 16;
  if (top < 4) top = Math.min(FRAME_H - h - 4, y + 20);
  tooltipEl.style.left = `${Math.max(4, left)}px`;
  tooltipEl.style.top = `${Math.max(4, top)}px`;
}

export function hideTooltip(): void {
  tooltipEl.hidden = true;
}

// ---------- toasts ----------

const MAX_TOASTS = 3;

export function toast(message: string, kind: 'info' | 'error' | 'good' = 'info'): void {
  // The same message twice in a row just restarts the newest toast.
  const last = toastEl.lastElementChild as HTMLDivElement | null;
  if (last && last.textContent === message && !last.classList.contains('out')) last.remove();
  while (toastEl.children.length >= MAX_TOASTS) toastEl.firstElementChild?.remove();
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.textContent = message;
  toastEl.append(el);
  setTimeout(() => el.classList.add('out'), 2600);
  setTimeout(() => el.remove(), 3100);
}

/** Clears all messages (for example when a fight starts). */
export function clearToasts(): void {
  toastEl.innerHTML = '';
}

/** Shows a core action's result: nothing on success, its reason on failure. */
export function report(result: { ok: boolean; reason?: string }, success?: string): boolean {
  if (!result.ok) toast(result.reason ?? 'That did not work', 'error');
  else if (success) toast(success, 'good');
  return result.ok;
}

// ---------- modals ----------

export interface ModalButton {
  label: string;
  value: string;
  primary?: boolean;
}

/** Shows a dialog and resolves with the pressed button's value ('' when dismissed). */
export function modal(title: string, bodyHtml: string, buttons: ModalButton[]): Promise<string> {
  return new Promise((resolve) => {
    modalEl.innerHTML = `<div class="modal-box panel">
      <h2>${esc(title)}</h2>
      <div class="modal-body">${bodyHtml}</div>
      <div class="modal-buttons">${buttons
        .map((b) => `<button class="${b.primary ? 'primary' : ''}" data-value="${esc(b.value)}">${esc(b.label)}</button>`)
        .join('')}</div>
    </div>`;
    modalEl.hidden = false;
    // On touch screens the tap that opened the dialog is followed by a click; don't let it close the dialog.
    const openedAt = performance.now();
    const close = (value: string): void => {
      modalEl.hidden = true;
      modalEl.innerHTML = '';
      modalEl.onclick = null;
      document.removeEventListener('keydown', onKey);
      resolve(value);
    };
    const onKey = (e: KeyboardEvent): void => {
      if (e.key === 'Escape') close('');
      if (e.key === 'Enter') close(buttons.find((b) => b.primary)?.value ?? '');
    };
    document.addEventListener('keydown', onKey);
    modalEl.onclick = (e) => {
      const target = e.target as HTMLElement;
      const button = target.closest<HTMLButtonElement>('button[data-value]');
      if (button) close(button.dataset.value ?? '');
      else if (target === modalEl && performance.now() - openedAt > 400) close('');
    };
  });
}

export async function confirm(title: string, bodyHtml: string, okLabel = 'Yes'): Promise<boolean> {
  return (await modal(title, bodyHtml, [{ label: 'Cancel', value: '' }, { label: okLabel, value: 'ok', primary: true }])) === 'ok';
}
