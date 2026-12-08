/**
 * The one way the screens change a run. Offline, act() is simply the core's
 * applyAction. Online it also queues the action for the server (online.ts), so
 * the server can replay it on its own copy of the run.
 */
import { applyAction, type Action, type ActionResults, type RunState } from '@grimfall/core';
import { record } from './online';

export function act<A extends Action>(run: RunState, a: A): ActionResults[A['t']] {
  const result = applyAction(run, a);
  record(run, a);
  return result;
}
