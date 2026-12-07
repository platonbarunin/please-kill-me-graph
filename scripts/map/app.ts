// «Карта сцены»: Sigma.js по заранее посчитанной раскладке (quartz/static/scene-map.json).
// Собирается в quartz/static/scenemap.js командой npm run map:build; запускается загрузчиком scenemap.inline.ts.
import Graph from "graphology"
import Sigma from "sigma"

type MapNode = { id: string; type: string; aliases: string[]; url: string; size: number; x: number; y: number }
type MapEdge = { s: string; t: string; kind: "member" | "mention"; w: number }

const LABELED = 25 // столько самых крупных узлов подписано при полном охвате карты

async function init(el: HTMLElement) {
  const root = el.dataset.root!
  const data: { nodes: MapNode[]; edges: MapEdge[] } = await (await fetch(el.dataset.data!)).json()
  const container = el.querySelector(".scene-map-canvas") as HTMLElement
  const search = el.querySelector('input[type="search"]') as HTMLInputElement
  const datalist = el.querySelector("datalist") as HTMLDataListElement
  const range = el.querySelector('input[type="range"]') as HTMLInputElement
  const output = el.querySelector("output") as HTMLOutputElement
  const boxes = [...el.querySelectorAll<HTMLInputElement>('.scene-map-types input[type="checkbox"]')]

  const css = (v: string) => getComputedStyle(document.documentElement).getPropertyValue(v).trim()
  const g = new Graph({ type: "undirected" })
  for (const n of data.nodes)
    g.addNode(n.id, { x: n.x, y: n.y, size: 2 + Math.sqrt(n.size) * 1.4, label: n.id, kind: n.type, url: n.url })
  for (const e of data.edges) {
    // человек и состоит в группе, и упоминает её — рисуем одну линию участия
    if (g.hasEdge(e.s, e.t)) {
      if (e.kind === "member") g.mergeEdgeAttributes(e.s, e.t, { kind: "member", w: 0 })
      continue
    }
    g.addEdge(e.s, e.t, { kind: e.kind, w: e.w })
  }
  const sizes = g.mapNodes((_, a) => a.size).sort((a, b) => b - a)

  const hidden = new Set<string>()
  let minW = Number(range.value)
  let hovered: string | null = null
  let focused: string | null = null
  let colors: Record<string, string> = {}
  const readColors = () => {
    colors = Object.fromEntries(["people", "bands", "labels", "magazines", "clubs"].map((t) => [t, css(`--node-${t}`)]))
    colors.dim = css("--lightgray")
    colors.edge = css("--gray")
    colors.member = css("--darkgray")
  }
  readColors()

  const active = () => hovered ?? focused
  const isNear = (n: string) => {
    const a = active()
    return !a || n === a || g.areNeighbors(n, a)
  }

  const renderer = new Sigma(g, container, {
    labelFont: css("--bodyFont") || "serif",
    labelColor: { color: css("--dark") },
    labelSize: 13,
    labelRenderedSizeThreshold: sizes[Math.min(LABELED, sizes.length) - 1] ?? 0,
    zIndex: true,
    labelDensity: 1.5, // по умолчанию сетка подписей слишком редкая — крупные имена теряются
    labelGridCellSize: 70,
    nodeReducer: (n, a) => {
      if (hidden.has(a.kind)) return { ...a, hidden: true }
      const near = isNear(n)
      return {
        ...a,
        color: near ? colors[a.kind] : colors.dim,
        label: near ? a.label : "",
        forceLabel: !!active() && near,
        highlighted: n === focused,
        zIndex: near ? 1 : 0,
      }
    },
    edgeReducer: (e, a) => {
      const [s, t] = g.extremities(e)
      if (hidden.has(g.getNodeAttribute(s, "kind")) || hidden.has(g.getNodeAttribute(t, "kind"))) return { ...a, hidden: true }
      const act = active()
      if (act && s !== act && t !== act) return { ...a, hidden: true }
      // у выделенного узла видны все связи, ползунок фильтрует только общую картину
      if (!act && a.kind === "mention" && a.w < minW) return { ...a, hidden: true }
      return a.kind === "member"
        ? { ...a, size: 1.6, color: colors.member }
        : { ...a, size: 0.5 + Math.min(a.w, 10) / 8, color: colors.edge }
    },
  })

  renderer.on("enterNode", ({ node }) => {
    hovered = node
    container.style.cursor = "pointer"
    renderer.refresh({ skipIndexation: true })
  })
  renderer.on("leaveNode", () => {
    hovered = null
    container.style.cursor = ""
    renderer.refresh({ skipIndexation: true })
  })
  renderer.on("clickNode", ({ node }) => {
    window.location.href = `${root}/${g.getNodeAttribute(node, "url")}`
  })

  // поиск по имени и алиасам («Нола Векслер» → Джерри Векслер)
  const byName = new Map<string, string>()
  for (const n of data.nodes) for (const name of [n.id, ...n.aliases]) byName.set(name.toLowerCase(), n.id)
  datalist.replaceChildren(
    ...[...new Set(data.nodes.flatMap((n) => [n.id, ...n.aliases]))].sort().map((v) => Object.assign(document.createElement("option"), { value: v })),
  )
  const focus = (id: string | null) => {
    focused = id
    renderer.refresh({ skipIndexation: true })
    const cam = renderer.getCamera()
    if (!id) return cam.animatedReset({ duration: 400 })
    const p = renderer.getNodeDisplayData(id)!
    cam.animate({ x: p.x, y: p.y, ratio: 0.35 }, { duration: 500 })
  }
  const onSearch = () => {
    const id = byName.get(search.value.trim().toLowerCase())
    if (id) {
      hidden.delete(g.getNodeAttribute(id, "kind"))
      boxes.forEach((b) => (b.checked = !hidden.has(b.value)))
      focus(id)
    }
  }
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape" && (focused || search.value)) {
      search.value = ""
      focus(null)
    }
  }
  const onRange = () => {
    minW = Number(range.value)
    output.value = range.value
    renderer.refresh({ skipIndexation: true })
  }
  const onBox = () => {
    hidden.clear()
    boxes.filter((b) => !b.checked).forEach((b) => hidden.add(b.value))
    renderer.refresh({ skipIndexation: true })
  }
  const onTheme = () => {
    readColors()
    renderer.setSetting("labelColor", { color: css("--dark") })
    renderer.refresh({ skipIndexation: true })
  }
  search.addEventListener("change", onSearch)
  document.addEventListener("keydown", onKey)
  range.addEventListener("input", onRange)
  boxes.forEach((b) => b.addEventListener("change", onBox))
  document.addEventListener("themechange", onTheme)

  const w = window as any
  w.addCleanup?.(() => {
    renderer.kill()
    document.removeEventListener("keydown", onKey)
    document.removeEventListener("themechange", onTheme)
  })
}

;(window as any).sceneMapInit = init
