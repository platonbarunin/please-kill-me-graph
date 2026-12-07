// Что видно на карте при выбранных типах объединений («Показать: группы, лейблы, журналы, клубы»).
export const ORG_TYPES = ["bands", "labels", "magazines", "clubs"] as const
export type OrgType = (typeof ORG_TYPES)[number]
export interface Edge {
  key: string
  s: string // в связи участия s — участник (человек или группа), t — объединение
  t: string
  kind: "member" | "mention"
  w: number
}
export const MIN_MENTIONS = 3 // столько раз надо рассказать о клубе или журнале, чтобы считаться связанным

/**
 * Все типы включены — вся сцена, линии только «кто где состоит» (упоминания видны у выбранной точки).
 * Иначе — объединения включённых типов и их участники (у лейбла это и группы, и сольные артисты);
 * у клубов и журналов ещё и те, кто рассказывает о них ≥ MIN_MENTIONS раз. Никакого «второго шага».
 */
export function view(types: Map<string, string>, edges: Edge[], shown: Set<string>) {
  const memberEdges = edges.filter((e) => e.kind === "member")
  if (ORG_TYPES.every((t) => shown.has(t))) {
    return { nodes: new Set(types.keys()), edges: new Set(memberEdges.map((e) => e.key)) }
  }
  const nodes = new Set([...types].filter(([, t]) => shown.has(t)).map(([id]) => id))
  const keep = new Set<string>()
  for (const e of memberEdges) {
    if (!shown.has(types.get(e.t)!)) continue
    keep.add(e.key)
    nodes.add(e.s)
  }
  for (const e of edges) {
    if (e.kind !== "mention" || e.w < MIN_MENTIONS) continue
    for (const [o, p] of [[e.s, e.t], [e.t, e.s]]) {
      const t = types.get(o)!
      if ((t === "clubs" || t === "magazines") && shown.has(t) && types.get(p) === "people") {
        keep.add(e.key)
        nodes.add(p)
      }
    }
  }
  return { nodes, edges: keep }
}
