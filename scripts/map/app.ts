// «Карта сцены»: Sigma.js по заранее посчитанной раскладке (quartz/static/scene-map.json).
// Собирается в quartz/static/scenemap.js командой npm run map:build; запускается загрузчиком scenemap.inline.ts.
import Graph from "graphology"
import Sigma from "sigma"
import { view, type Lens, type Edge } from "./lens"

type MapNode = { id: string; type: string; aliases: string[]; url: string; size: number; x: number; y: number }
type MapEdge = { s: string; t: string; kind: "member" | "mention"; w: number }

const LABELED = 25 // столько самых крупных узлов подписано при полном охвате карты

async function init(el: HTMLElement) {
  const root = el.dataset.root!
  const data: { nodes: MapNode[]; edges: MapEdge[] } = await (await fetch(el.dataset.data!)).json()
  const container = el.querySelector(".scene-map-canvas") as HTMLElement
  const search = el.querySelector('input[type="search"]') as HTMLInputElement | null
  const datalist = el.querySelector("datalist") as HTMLDataListElement | null
  const range = el.querySelector('input[type="range"]') as HTMLInputElement | null
  // превью на главной (data-mode="preview"): без панели, без масштаба колесом, клик ведёт на страницу карты
  const output = el.querySelector("output") as HTMLOutputElement
  const lenses = [...el.querySelectorAll<HTMLInputElement>('.scene-map-lens input[type="radio"]')]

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
  const preview = el.dataset.mode === "preview"
  // на главной поле ниже — меньше подписей, иначе их раздвигание ломает раскладку
  const labelThreshold = sizes[Math.min(preview ? 12 : LABELED, sizes.length) - 1] ?? 0

  const types = new Map(g.mapNodes((n, a) => [n, a.kind] as [string, string]))
  const edgeList: Edge[] = g.mapEdges((key, a, s, t) => ({ key, s, t, kind: a.kind, w: a.w }))
  let minW = Number(range?.value ?? 3)
  let lens: Lens = "all"
  let vis = view(types, edgeList, lens, minW)
  const recompute = () => {
    vis = view(types, edgeList, lens, minW)
    // кадр по видимым узлам, чтобы выбранная часть сцены заняла всё поле
    const xs: number[] = [], ys: number[] = []
    vis.nodes.forEach((n) => (xs.push(g.getNodeAttribute(n, "x")), ys.push(g.getNodeAttribute(n, "y"))))
    renderer.setCustomBBox(lens === "all" || !xs.length ? null
      : { x: [Math.min(...xs), Math.max(...xs) + (Math.max(...xs) - Math.min(...xs)) * 0.2], y: [Math.min(...ys), Math.max(...ys)] }) // справа — место под подписи
    renderer.setSetting("labelRenderedSizeThreshold", lens === "all" ? labelThreshold : 0) // узлов мало — подписать все
    renderer.refresh()
  }
  // связь видна: по фильтру, а на всей сцене у выделенного узла — все его связи, даже слабее порога
  const edgeShown = (e: string) => {
    if (vis.edges.has(e)) return true
    const act = active()
    return lens === "all" && !!act && g.hasExtremity(e, act)
  }
  let labeled = new Set<string>() // подписаны всегда (крупные; в режиме «смотреть через» — все видимые)
  let hovered: string | null = null
  let focused: string | null = null
  let colors: Record<string, string> = {}
  const readColors = () => {
    colors = Object.fromEntries(["people", "bands", "labels", "magazines", "clubs"].map((t) => [t, css(`--node-${t}`)]))
    colors.dim = css("--lightgray")
    colors.edge = css("--gray")
    colors.member = css("--darkgray")
    colors.label = css("--dark")
    colors.labelText = css("--light")
  }
  readColors()

  const active = () => hovered ?? focused
  const isNear = (n: string) => {
    const a = active()
    return !a || n === a || (g.areNeighbors(n, a) && edgeShown(g.edge(n, a)!))
  }

  const renderer = new Sigma(g, container, {
    labelFont: css("--bodyFont") || "serif",
    labelColor: { color: css("--dark") },
    labelSize: 13,
    labelRenderedSizeThreshold: labelThreshold,
    zIndex: true,
    enableCameraZooming: !preview,
    // подпись при наведении: тёмная плашка со светлым текстом, как заголовки сайта (у Sigma — белая, сливается с фоном)
    defaultDrawNodeHover: (ctx, d, st) => {
      if (!d.label) return
      const size = st.labelSize + 1
      ctx.font = `600 ${size}px ${st.labelFont}`
      const w = ctx.measureText(d.label).width
      const pad = 5
      const x = d.x + d.size + 4
      ctx.fillStyle = colors.label
      ctx.fillRect(x - pad, d.y - size / 2 - pad, w + 2 * pad, size + 2 * pad)
      ctx.beginPath()
      ctx.arc(d.x, d.y, d.size + 2, 0, Math.PI * 2)
      ctx.fill()
      ctx.fillStyle = d.color
      ctx.beginPath()
      ctx.arc(d.x, d.y, d.size, 0, Math.PI * 2)
      ctx.fill()
      ctx.fillStyle = colors.labelText
      ctx.textBaseline = "middle"
      ctx.fillText(d.label, x, d.y + 1)
    },
    labelDensity: 1.5, // по умолчанию сетка подписей слишком редкая — крупные имена теряются
    labelGridCellSize: 70,
    nodeReducer: (n, a) => {
      if (!vis.nodes.has(n)) return { ...a, hidden: true }
      const near = isNear(n)
      return {
        ...a,
        color: near ? colors[a.kind] : colors.dim,
        label: near ? a.label : "",
        forceLabel: active() ? near : labeled.has(n),
        highlighted: n === focused,
        zIndex: near ? 1 : 0,
      }
    },
    edgeReducer: (e, a) => {
      const act = active()
      if ((act && !g.hasExtremity(e, act)) || !edgeShown(e)) return { ...a, hidden: true }
      return a.kind === "member"
        ? { ...a, size: 1.6, color: colors.member }
        : { ...a, size: 0.5 + Math.min(a.w, 10) / 8, color: colors.edge }
    },
  })

  // «Расставить заново»: исходная раскладка + раздвинуть подписанные точки, чтобы подписи не накладывались
  const orig = new Map(data.nodes.map((n) => [n.id, { x: n.x, y: n.y }]))
  const measure = document.createElement("canvas").getContext("2d")!
  function arrange() {
    orig.forEach((p, n) => g.mergeNodeAttributes(n, p))
    recompute()
    if (!renderer.getCustomBBox()) renderer.setCustomBBox(renderer.getBBox()) // раздвигание не должно менять масштаб
    renderer.getCamera().setState({ x: 0.5, y: 0.5, ratio: 1, angle: 0 })
    renderer.refresh()
    const big = (n: string) => lens !== "all" || g.getNodeAttribute(n, "size") >= labelThreshold
    labeled = new Set([...vis.nodes].filter(big))
    const fs = renderer.getSetting("labelSize")
    measure.font = `${fs}px ${renderer.getSetting("labelFont")}`
    // прямоугольник «точка + подпись» в пикселях экрана
    const items = [...labeled].map((n) => {
      const p = renderer.graphToViewport(g.getNodeAttributes(n) as { x: number; y: number })
      const r = g.getNodeAttribute(n, "size")
      return { n, x: p.x, y: p.y, l: r + 2, w: r + 5 + measure.measureText(n).width, h: Math.max(r, fs / 2) + 3 }
    })
    for (let it = 0; it < 300; it++) {
      let moved = false
      for (let i = 0; i < items.length; i++)
        for (let j = i + 1; j < items.length; j++) {
          const a = items[i], b = items[j]
          const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x - a.l, b.x - b.l)
          const oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y - a.h, b.y - b.h)
          if (ox <= 0 || oy <= 0) continue
          moved = true
          // раздвигаем по оси, где перекрытие меньше: подписи широкие, поэтому чаще по вертикали
          if (oy <= ox) { const d = (oy / 2 + 1) * (a.y <= b.y ? -1 : 1); a.y += d; b.y -= d }
          else { const d = (ox / 2 + 1) * (a.x <= b.x ? -1 : 1); a.x += d; b.x -= d }
        }
      if (!moved) break
    }
    for (const it of items) g.mergeNodeAttributes(it.n, renderer.viewportToGraph({ x: it.x, y: it.y }))
    renderer.refresh()
  }
  const resetBtn = Object.assign(document.createElement("button"), {
    type: "button", className: "scene-map-reset", textContent: "Расставить заново",
  })
  resetBtn.addEventListener("click", () => {
    focused = null
    if (search) search.value = ""
    arrange()
  })
  container.append(resetBtn)
  arrange()

  ;(window as any).sceneMap = renderer // для отладки в консоли браузера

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
  // перетаскивание точки: связи тянутся за ней; после перетаскивания клик не открывает карточку
  let dragged: string | null = null
  let moved = false
  renderer.on("downNode", ({ node }) => {
    dragged = node
    moved = false
    if (!renderer.getCustomBBox()) renderer.setCustomBBox(renderer.getBBox()) // иначе карта перемасштабируется на ходу
  })
  renderer.on("moveBody", ({ event }) => {
    if (!dragged) return
    moved = true
    const p = renderer.viewportToGraph(event)
    const dx = p.x - g.getNodeAttribute(dragged, "x")
    const dy = p.y - g.getNodeAttribute(dragged, "y")
    g.mergeNodeAttributes(dragged, { x: p.x, y: p.y })
    // соседи тянутся за точкой, тем сильнее, чем крепче связь — группа растягивается, подписи расходятся
    g.forEachEdge(dragged, (e, a, s, t) => {
      const n = s === dragged ? t : s
      if (!vis.nodes.has(n) || !edgeShown(e)) return
      const k = a.kind === "member" ? 0.6 : Math.min(a.w, 10) / 20
      g.mergeNodeAttributes(n, { x: g.getNodeAttribute(n, "x") + dx * k, y: g.getNodeAttribute(n, "y") + dy * k })
    })
    event.preventSigmaDefault() // не двигать при этом саму карту
    event.original.preventDefault()
    event.original.stopPropagation()
  })
  const drop = () => (dragged = null)
  renderer.on("upNode", drop)
  renderer.on("upStage", drop)

  renderer.on("clickNode", ({ node }) => {
    if (moved) return void (moved = false)
    window.location.href = preview
      ? `${root}/karta?n=${encodeURIComponent(node)}`
      : `${root}/${g.getNodeAttribute(node, "url")}`
  })

  // поиск по имени и алиасам («Нола Векслер» → Джерри Векслер)
  const byName = new Map<string, string>()
  for (const n of data.nodes) for (const name of [n.id, ...n.aliases]) byName.set(name.toLowerCase(), n.id)
  datalist?.replaceChildren(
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
    const id = byName.get(search!.value.trim().toLowerCase())
    if (id) {
      if (!vis.nodes.has(id)) {
        lens = "all"
        lenses.forEach((l) => (l.checked = l.value === "all"))
        vis = view(types, edgeList, lens, minW)
      }
      focus(id)
    }
  }
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape" && (focused || search?.value)) {
      if (search) search.value = ""
      focus(null)
    }
  }
  const onRange = () => {
    minW = Number(range!.value)
    output.value = range!.value
    recompute()
  }
  const onLens = () => {
    lens = (lenses.find((l) => l.checked)?.value ?? "all") as Lens
    focused = null
    arrange()
  }
  const onTheme = () => {
    readColors()
    renderer.setSetting("labelColor", { color: css("--dark") })
    renderer.refresh({ skipIndexation: true })
  }
  search?.addEventListener("change", onSearch)
  document.addEventListener("keydown", onKey)
  range?.addEventListener("input", onRange)
  lenses.forEach((l) => l.addEventListener("change", onLens))
  document.addEventListener("themechange", onTheme)

  // пришли с главной по клику на точку: /karta?n=Имя
  const fromHome = new URLSearchParams(location.search).get("n")
  if (fromHome && g.hasNode(fromHome)) {
    if (search) search.value = fromHome
    focus(fromHome)
  }

  const w = window as any
  w.addCleanup?.(() => {
    renderer.kill()
    document.removeEventListener("keydown", onKey)
    document.removeEventListener("themechange", onTheme)
  })
}

;(window as any).sceneMapInit = init
