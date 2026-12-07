// «Карта сцены»: Sigma.js по заранее посчитанной раскладке (quartz/static/scene-map.json).
// Собирается в quartz/static/scenemap.js командой npm run map:build; запускается загрузчиком scenemap.inline.ts.
// Идея: по умолчанию видно только «кто где состоит»; клик по точке выделяет её и все её связи, остальное уходит в фон.
import Graph from "graphology"
import Sigma from "sigma"
import { createNodeBorderProgram } from "@sigma/node-border"
import { view, ORG_TYPES, type Edge } from "./lens"

type MapNode = { id: string; type: string; aliases: string[]; url: string; size: number; x: number; y: number }
type MapEdge = { s: string; t: string; kind: "member" | "mention"; w: number }

const LABELED = 25 // столько самых крупных точек подписано на всей сцене
const NEIGHBOR_LABELS = 15 // у выделенной точки подписи всегда у участия и самых частых упоминаний, остальные — если есть место
const TYPE_NAME: Record<string, string> = {
  people: "человек", bands: "группа", labels: "лейбл", magazines: "журнал", clubs: "клуб или место",
}

// смешать два цвета #rrggbb; t=0 — первый, t=1 — второй
function mix(a: string, b: string, t: number) {
  const p = (c: string) => (/^#[0-9a-f]{6}$/i.test(c) ? [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)) : null)
  const x = p(a), y = p(b)
  if (!x || !y) return b
  return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("")
}

async function init(el: HTMLElement) {
  const root = el.dataset.root!
  const data: { nodes: MapNode[]; edges: MapEdge[] } = await (await fetch(el.dataset.data!)).json()
  const container = el.querySelector(".scene-map-canvas") as HTMLElement
  const search = el.querySelector('input[type="search"]') as HTMLInputElement | null
  const datalist = el.querySelector("datalist") as HTMLDataListElement | null
  const boxes = [...el.querySelectorAll<HTMLInputElement>('.scene-map-types input[type="checkbox"]')]
  // превью на главной (data-mode="preview"): без панели и масштаба колесом, клик ведёт на страницу карты
  const preview = el.dataset.mode === "preview"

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
  // сколько крупных точек подписать: по площади поля (на маленьком экране меньше), иначе раздвигание подписей ломает раскладку
  const thresholdFor = () => {
    const room = Math.floor((container.clientWidth * container.clientHeight) / 18000)
    const n = Math.max(5, Math.min(preview ? 12 : LABELED, room))
    return sizes[Math.min(n, sizes.length) - 1] ?? 0
  }
  let labelThreshold = thresholdFor()

  const types = new Map(g.mapNodes((n, a) => [n, a.kind] as [string, string]))
  const edgeList: Edge[] = g.mapEdges((key, a, s, t) => ({ key, s, t, kind: a.kind, w: a.w }))
  let shown = new Set<string>(ORG_TYPES)
  const wholeScene = () => ORG_TYPES.every((t) => shown.has(t))
  let vis = view(types, edgeList, shown)

  let labeled = new Set<string>() // подписаны всегда (крупные; при фильтре — все видимые)
  let hovered: string | null = null
  let focused: string | null = null
  let ego = new Set<string>() // выделенная точка и её соседи
  let egoLabels = new Set<string>()
  let colors: Record<string, string> = {}
  const readColors = () => {
    colors = Object.fromEntries(["people", "bands", "labels", "magazines", "clubs"].map((t) => [t, css(`--node-${t}`)]))
    colors.bg = css("--light")
    colors.faint = mix(colors.bg, css("--lightgray"), 0.45) // почти фон: всё, что не относится к выделенной точке
    colors.edge = css("--gray")
    colors.strong = css("--dark")
    colors.label = css("--dark")
    colors.labelText = css("--light")
  }
  readColors()

  const active = () => hovered ?? focused
  const setEgo = () => {
    const a = active()
    ego = new Set(a ? [a, ...g.neighbors(a)] : [])
    // подписать участие и самые частые упоминания; прочие соседи подпишутся, если хватит места
    egoLabels = new Set(a ? [a] : [])
    if (a) {
      const ranked = g.mapEdges(a, (_e, at, s, t) => ({ n: s === a ? t : s, k: at.kind === "member" ? 1e9 : at.w }))
      ranked.sort((x, y) => y.k - x.k).slice(0, NEIGHBOR_LABELS).forEach((r) => egoLabels.add(r.n))
    }
  }

  const nodeStyle = (n: string, a: Record<string, any>): Record<string, any> => {
    const act = active()
    if (act) {
      // выделение: точка и все её соседи — ярко, даже если скрыты фильтром; остальное — почти фон
      if (ego.has(n)) return { ...a, color: colors[a.kind], forceLabel: egoLabels.has(n), highlighted: n === act, zIndex: 2 }
      if (!vis.nodes.has(n)) return { ...a, hidden: true }
      return { ...a, color: colors.faint, label: "", zIndex: 0 }
    }
    if (!vis.nodes.has(n)) return { ...a, hidden: true }
    return { ...a, color: colors[a.kind], forceLabel: labeled.has(n), zIndex: 1 }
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
    // лёгкая обводка: соседние точки одного цвета не сливаются
    defaultNodeType: "bordered",
    nodeProgramClasses: {
      bordered: createNodeBorderProgram({
        borders: [
          { size: { value: 1, mode: "pixels" }, color: { attribute: "borderColor" } },
          { size: { fill: true }, color: { attribute: "color" } },
        ],
      }),
    },
    nodeReducer: (n, a) => {
      const r = nodeStyle(n, a)
      // у приглушённых точек обводка почти не видна, чтобы они оставались фоном
      return { ...r, borderColor: mix(r.color, colors.strong, r.color === colors.faint ? 0.12 : 0.45) } as typeof a
    },
    edgeReducer: (e, a) => {
      const act = active()
      if (act) {
        // у выделенной точки видны все связи: участие толстой линией, упоминания — по силе
        if (!g.hasExtremity(e, act)) return { ...a, hidden: true }
        return a.kind === "member"
          ? { ...a, size: 2.4, color: colors.strong, zIndex: 2 }
          : { ...a, size: 0.8 + Math.min(a.w, 10) / 5, color: colors.edge, zIndex: 1 }
      }
      if (!vis.edges.has(e)) return { ...a, hidden: true }
      return { ...a, size: a.kind === "member" ? 1.4 : 0.6, color: colors.edge }
    },
  })

  // плашка выделенной точки: имя, что это, сколько связей, ссылка на карточку
  const card = Object.assign(document.createElement("div"), { className: "scene-map-card", hidden: true })
  card.setAttribute("aria-live", "polite")
  const showCard = () => {
    if (!focused || preview) return void (card.hidden = true)
    const n = focused
    const members = g.filterEdges(n, (_, a) => a.kind === "member").length
    const mentions = g.degree(n) - members
    card.replaceChildren(
      Object.assign(document.createElement("strong"), { textContent: n }),
      Object.assign(document.createElement("span"), {
        textContent: `${TYPE_NAME[g.getNodeAttribute(n, "kind")]}, участие: ${members}, упоминания: ${mentions}`,
      }),
      Object.assign(document.createElement("a"), { href: `${root}/${g.getNodeAttribute(n, "url")}`, textContent: "Открыть карточку" }),
    )
    card.hidden = false
  }
  container.append(card)

  // «Расставить заново»: исходная раскладка + раздвинуть подписанные точки, чтобы подписи не накладывались
  const orig = new Map(data.nodes.map((n) => [n.id, { x: n.x, y: n.y }]))
  const measure = document.createElement("canvas").getContext("2d")!
  // раздвинуть точки с подписями (в пикселях экрана), пока подписи не перестанут накладываться
  function relaxLabels(nodes: Set<string>) {
    const fs = renderer.getSetting("labelSize")
    measure.font = `${fs}px ${renderer.getSetting("labelFont")}`
    // прямоугольник «точка + подпись» в пикселях экрана
    const items = [...nodes].map((n) => {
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

  function arrange() {
    orig.forEach((p, n) => g.mergeNodeAttributes(n, p))
    vis = view(types, edgeList, shown)
    labelThreshold = thresholdFor()
    // кадр по видимым точкам, чтобы выбранная часть сцены заняла всё поле; справа — место под подписи
    const xs: number[] = [], ys: number[] = []
    vis.nodes.forEach((n) => (xs.push(g.getNodeAttribute(n, "x")), ys.push(g.getNodeAttribute(n, "y"))))
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
    renderer.setCustomBBox(null)
    renderer.refresh()
    renderer.setCustomBBox(wholeScene() || !xs.length ? renderer.getBBox() : { x: [x0, x1 + (x1 - x0) * 0.2], y: [y0, y1] })
    renderer.setSetting("labelRenderedSizeThreshold", wholeScene() ? labelThreshold : 0)
    renderer.getCamera().setState({ x: 0.5, y: 0.5, ratio: 1, angle: 0 })
    renderer.refresh()
    labeled = new Set([...vis.nodes].filter((n) => !wholeScene() || g.getNodeAttribute(n, "size") >= labelThreshold))
    relaxLabels(labeled)
  }

  // выделить точку: все её связи, камера охватывает её соседей
  const focus = (id: string | null) => {
    focused = id
    if (search && !id) search.value = ""
    setEgo()
    showCard()
    renderer.refresh({ skipIndexation: true })
    const cam = renderer.getCamera()
    if (!id) return cam.animatedReset({ duration: 400 })
    const pts = [...ego].map((n) => renderer.getNodeDisplayData(n)!)
    const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y)
    const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys))
    cam
      .animate(
        { x: (Math.max(...xs) + Math.min(...xs)) / 2, y: (Math.max(...ys) + Math.min(...ys)) / 2, ratio: Math.min(1, Math.max(0.15, span * 1.35)) },
        { duration: 500 },
      )
      .then(() => focused === id && relaxLabels(egoLabels)) // участники стоят вплотную к группе — развести подписи
  }

  const resetBtn = Object.assign(document.createElement("button"), {
    type: "button", className: "scene-map-reset", textContent: "Расставить заново",
  })
  resetBtn.addEventListener("click", () => {
    focus(null)
    arrange()
  })
  container.append(resetBtn)
  arrange()

  ;(window as any).sceneMap = renderer // для отладки в консоли браузера

  renderer.on("enterNode", ({ node }) => {
    hovered = node
    setEgo()
    container.style.cursor = "pointer"
    renderer.refresh({ skipIndexation: true })
  })
  renderer.on("leaveNode", () => {
    hovered = null
    setEgo()
    container.style.cursor = ""
    renderer.refresh({ skipIndexation: true })
  })

  // перетаскивание точки: соседи тянутся за ней; после перетаскивания клик не срабатывает
  let dragged: string | null = null
  let moved = false
  renderer.on("downNode", ({ node }) => {
    dragged = node
    moved = false
  })
  renderer.on("moveBody", ({ event }) => {
    if (!dragged) return
    moved = true
    const p = renderer.viewportToGraph(event)
    const dx = p.x - g.getNodeAttribute(dragged, "x")
    const dy = p.y - g.getNodeAttribute(dragged, "y")
    g.mergeNodeAttributes(dragged, { x: p.x, y: p.y })
    // соседи тянутся тем сильнее, чем крепче связь — группа растягивается, подписи расходятся
    g.forEachEdge(dragged, (e, a, s, t) => {
      const n = s === dragged ? t : s
      if (!vis.edges.has(e) && !ego.has(n)) return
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

  // клик выделяет точку (на главной — открывает её на большой карте), двойной клик открывает карточку
  renderer.on("clickNode", ({ node }) => {
    if (moved) return void (moved = false)
    if (preview) return void (window.location.href = `${root}/karta?n=${encodeURIComponent(node)}`)
    if (search) search.value = node
    focus(focused === node ? null : node)
  })
  renderer.on("doubleClickNode", ({ node, event }) => {
    event.preventSigmaDefault()
    if (!preview) window.location.href = `${root}/${g.getNodeAttribute(node, "url")}`
  })
  renderer.on("clickStage", () => {
    if (focused) focus(null)
  })

  // поиск по имени и алиасам («Нола Векслер» → Джерри Векслер)
  const byName = new Map<string, string>()
  for (const n of data.nodes) for (const name of [n.id, ...n.aliases]) byName.set(name.toLowerCase(), n.id)
  datalist?.replaceChildren(
    ...[...new Set(data.nodes.flatMap((n) => [n.id, ...n.aliases]))].sort().map((v) => Object.assign(document.createElement("option"), { value: v })),
  )
  const onSearch = () => {
    const id = byName.get(search!.value.trim().toLowerCase())
    if (id) focus(id)
  }
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape" && focused) focus(null)
  }
  const onTypes = () => {
    shown = new Set(boxes.filter((b) => b.checked).map((b) => b.value))
    if (!shown.size) shown = new Set(ORG_TYPES) // ничего не выбрано — показываем всю сцену
    focus(null)
    arrange()
  }
  const onTheme = () => {
    readColors()
    renderer.setSetting("labelColor", { color: css("--dark") })
    renderer.refresh({ skipIndexation: true })
  }
  search?.addEventListener("change", onSearch)
  document.addEventListener("keydown", onKey)
  boxes.forEach((b) => b.addEventListener("change", onTypes))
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
