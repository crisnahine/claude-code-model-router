import { micrograms } from "./amounts.js";

const MOST = 6;

/** Whether the way `a` goes before `b` (docs/cassettes.md, 4.3). `whole` starts with the highest strength. */
function before(a, b) {
  if (a.count !== b.count) return a.count < b.count;
  if ((a.half === null) !== (b.half === null)) return a.half === null;
  const at = a.whole.findIndex((pieces, n) => pieces !== b.whole[n]);
  return at >= 0 && a.whole[at] > b.whole[at];
}

/**
 * The best way to make up a dose from articles that are sorted by strength, the highest first. `has(article)` is how many pieces there are.
 * @returns {?{whole: number[], half: ?number, count: number}} pieces per article, and the place of the article that is halved
 */
export function bestWay(articles, dose, has) {
  const weights = articles.map((article) => micrograms(article.strength));
  let best = null;

  const fill = (n, left, whole, half, count) => {
    if (left === 0) {
      const way = { whole: articles.map((_, i) => whole[i] ?? 0), half, count };
      if (!best || before(way, best)) best = way;
      return;
    }
    if (n === articles.length || count === MOST) return;
    const taken = half === n ? 1 : 0;
    const most = Math.min(Math.floor(left / weights[n]), MOST - count, has(articles[n]) - taken);
    for (let pieces = Math.max(most, 0); pieces >= 0; pieces -= 1) {
      fill(n + 1, left - pieces * weights[n], [...whole, pieces], half, count + pieces);
    }
  };

  const amount = micrograms(dose);
  fill(0, amount, [], null, 0);
  articles.forEach((article, n) => {
    const half = micrograms(article.strength / 2);
    if (article.halves && half <= amount && has(article) > 0) fill(0, amount - half, [], n, 1);
  });
  return best;
}
