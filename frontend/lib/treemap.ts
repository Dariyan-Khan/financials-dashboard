export type Box = { x: number; y: number; w: number; h: number };

/** Fill a box with tiles sized by weight, biggest first, keeping each close to square. */
export function squarify<T>(items: T[], weigh: (item: T) => number, box: Box) {
  const sorted = [...items].sort((a, b) => weigh(b) - weigh(a));
  const total = sorted.reduce((sum, i) => sum + weigh(i), 0) || 1;
  const areas = sorted.map((i) => (weigh(i) / total) * box.w * box.h);
  const out: { item: T; box: Box }[] = [];
  let { x, y, w, h } = box;
  let start = 0;
  while (start < sorted.length) {
    const side = Math.min(w, h);
    // The longest-to-shortest ratio of the least square tile in a row.
    const worst = (row: number[]) => {
      const depth = row.reduce((a, b) => a + b, 0) / side;
      return Math.max(...row.map((a) => Math.max(a / depth / depth, (depth * depth) / a)));
    };
    let end = start + 1;
    while (end < areas.length
      && worst(areas.slice(start, end + 1)) <= worst(areas.slice(start, end))) end++;
    const depth = areas.slice(start, end).reduce((a, b) => a + b, 0) / side;
    let along = 0;
    for (let n = start; n < end; n++) {
      const length = areas[n]! / depth;
      out.push({
        item: sorted[n]!,
        box: w >= h
          ? { x, y: y + along, w: depth, h: length }
          : { x: x + along, y, w: length, h: depth },
      });
      along += length;
    }
    if (w >= h) { x += depth; w -= depth; } else { y += depth; h -= depth; }
    start = end;
  }
  return out;
}
