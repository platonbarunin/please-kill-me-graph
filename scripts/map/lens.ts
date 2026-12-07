// «Смотреть через»: какие узлы и связи видны на карте при выбранном типе объединений.
export type Lens = "all" | "bands" | "clubs" | "labels" | "magazines"
export interface Edge {
  key: string
  s: string
  t: string
  kind: "member" | "mention"
  w: number
}

/**
 * all — вся карта: участие всегда, упоминания от minW.
 * Иначе: все объединения выбранного типа; люди, которые в них состоят или упоминают их ≥ minW раз;
 * и группы этих людей (для «групп» — их лейблы), чтобы было видно, какие группы связаны с клубом или журналом.
 */
export function view(types: Map<string, string>, edges: Edge[], lens: Lens, minW: number) {
  const strong = (e: Edge) => e.kind === "member" || e.w >= minW
  if (lens === "all") {
    return { nodes: new Set(types.keys()), edges: new Set(edges.filter(strong).map((e) => e.key)) }
  }
  const second = lens === "bands" ? "labels" : "bands"
  const nodes = new Set([...types].filter(([, t]) => t === lens).map(([id]) => id))
  const keep = new Set<string>()
  const people = new Set<string>()
  for (const e of edges) {
    for (const [c, p] of [[e.s, e.t], [e.t, e.s]]) {
      if (types.get(c) === lens && types.get(p) === "people" && strong(e)) {
        keep.add(e.key)
        people.add(p)
      }
    }
  }
  for (const e of edges) {
    if (e.kind !== "member") continue
    for (const [p, o] of [[e.s, e.t], [e.t, e.s]]) {
      if (people.has(p) && types.get(o) === second) {
        keep.add(e.key)
        nodes.add(o)
      }
    }
  }
  for (const p of people) nodes.add(p)
  return { nodes, edges: keep }
}
