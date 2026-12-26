export const SD = 14.468025705280537;
export function erf(x: number) {
  const s = x < 0 ? -1 : 1,
    a = Math.abs(x),
    t = 1 / (1 + 0.3275911 * a);
  return (
    s *
    (1 -
      ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) *
        t +
        0.254829592) *
        t *
        Math.exp(-a * a))
  );
}
export function ncdf(x: number) {
  return 0.5 * (1 + erf(x / Math.SQRT2));
}
export function notieCover(m: number, line: number) {
  const fh = ncdf((0.5 - m) / SD),
    fl = ncdf((-0.5 - m) / SD),
    tie = fh - fl;
  if (Math.abs(line) <= 0.5) return (1 - fh) / (1 - tie);
  const pr = ncdf((m + line) / SD);
  return line < 0 ? pr / (1 - tie) : (pr - tie) / (1 - tie);
}
export function marginOdds(m: number) {
  const h1 = notieCover(m, -0.5),
    h5 = notieCover(m, -4.5),
    h10 = notieCover(m, -9.5);
  const a5 = 1 - notieCover(m, 4.5),
    a10 = 1 - notieCover(m, 9.5);
  return {
    homeCover: h5,
    away: [Math.max(0, 1 - h1 - a5), Math.max(0, a5 - a10), a10],
    home: [Math.max(0, h1 - h5), Math.max(0, h5 - h10), h10],
  };
}
