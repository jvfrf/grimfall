/**
 * Powers computed with plain + − × ÷ only. Browsers and Node agree exactly on
 * those, but not on Math.pow, Math.exp or Math.log, which may round the last
 * digit differently. A run checked by the server must come out identical in
 * every browser, so the core never uses those.
 */

/** b to a whole-number power n ≥ 0, by repeated multiplication. */
export function powInt(b: number, n: number): number {
  let out = 1;
  for (let i = 0; i < n; i++) out *= b;
  return out;
}

const LN2 = 0.6931471805599453;

/** The natural log of x > 0, by halving into [0.5, 1) and the atanh series. */
function ln(x: number): number {
  let k = 0;
  while (x >= 1) { x *= 0.5; k++; }
  while (x < 0.5) { x *= 2; k--; }
  const z = (x - 1) / (x + 1);
  const z2 = z * z;
  let term = z;
  let sum = 0;
  for (let i = 1; i < 60; i += 2) {
    sum += term / i;
    term *= z2;
  }
  return 2 * sum + k * LN2;
}

/** e to the power x, by splitting off whole halvings of ln 2 and a Taylor series. */
function exp(x: number): number {
  let n = 0;
  while (x < 0) { x += LN2; n++; }
  while (x >= LN2) { x -= LN2; n--; }
  let term = 1;
  let sum = 1;
  for (let i = 1; i < 30; i++) {
    term = (term * x) / i;
    sum += term;
  }
  for (; n > 0; n--) sum *= 0.5;
  for (; n < 0; n++) sum *= 2;
  return sum;
}

/** u to any real power e, for u ≥ 0 (0 stays 0). */
export function powReal(u: number, e: number): number {
  if (u <= 0) return 0;
  if (u === 1 || e === 0) return 1;
  return exp(e * ln(u));
}
