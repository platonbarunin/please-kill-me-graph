// Раскладка «Карты сцены»: ForceAtlas2 по build/map/graph.json → data/map_layout.json.
// Запуск: npm run map:layout [-- --fresh]. Без --fresh стартует с прежних координат, чтобы карта не «переворачивалась».
import fs from "node:fs"
import assert from "node:assert"
import Graph from "graphology"
import forceAtlas2 from "graphology-layout-forceatlas2"

const OUT = "data/map_layout.json"
const fresh = process.argv.includes("--fresh")
const data = JSON.parse(fs.readFileSync("build/map/graph.json", "utf8"))
const old = !fresh && fs.existsSync(OUT) ? JSON.parse(fs.readFileSync(OUT, "utf8")) : {}

let seed = 42 // детерминированный «случай», чтобы --fresh давал одну и ту же карту
const rand = () => ((seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296) * 100 - 50

const g = new Graph({ type: "undirected" })
for (const n of data.nodes) g.addNode(n.id)
for (const e of data.edges) {
  const w = e.kind === "member" ? 5 : Math.min(e.w, 10) / 2
  // человек может и состоять в группе, и упоминать её — веса складываются
  g.updateEdge(e.s, e.t, (a) => ({ weight: (a.weight || 0) + w }))
}

// старт: прежние координаты; новые — в центр масс уже размещённых соседей, иначе случайно
for (const id of g.nodes()) if (old[id]) g.mergeNodeAttributes(id, { x: old[id][0], y: old[id][1] })
let todo = g.nodes().filter((id) => !old[id])
for (let progress = true; progress; ) {
  progress = false
  for (const id of [...todo]) {
    const known = g.neighbors(id).filter((j) => g.hasNodeAttribute(j, "x"))
    if (!known.length) continue
    const avg = (k) => known.reduce((s, j) => s + g.getNodeAttribute(j, k), 0) / known.length
    g.mergeNodeAttributes(id, { x: avg("x") + rand() / 50, y: avg("y") + rand() / 50 })
    todo = todo.filter((t) => t !== id)
    progress = true
  }
}
for (const id of todo) g.mergeNodeAttributes(id, { x: rand(), y: rand() })

const before = Object.fromEntries(g.nodes().map((id) => [id, [g.getNodeAttribute(id, "x"), g.getNodeAttribute(id, "y")]]))
const settings = { ...forceAtlas2.inferSettings(g), barnesHutOptimize: true, edgeWeightInfluence: 1 }
forceAtlas2.assign(g, { iterations: 500, settings, getEdgeWeight: "weight" })

// узлы без связей ForceAtlas2 выталкивает далеко в углы — ставим их кольцом сразу за краем связной части
const lonely = g.nodes().filter((id) => g.degree(id) === 0)
const cx = (k) => g.nodes().filter((id) => g.degree(id) > 0).reduce((s, id, _, a) => s + g.getNodeAttribute(id, k) / a.length, 0)
const [mx, my] = [cx("x"), cx("y")]
const ring = 1.05 * Math.max(...g.nodes().filter((id) => g.degree(id) > 0).map((id) => Math.hypot(g.getNodeAttribute(id, "x") - mx, g.getNodeAttribute(id, "y") - my)))
lonely.forEach((id, i) => {
  const a = (2 * Math.PI * i) / lonely.length + 0.3
  g.mergeNodeAttributes(id, { x: mx + ring * Math.cos(a), y: my + ring * Math.sin(a) })
})

const out = {}
for (const id of g.nodes()) out[id] = [Math.round(g.getNodeAttribute(id, "x") * 10) / 10, Math.round(g.getNodeAttribute(id, "y") * 10) / 10]

// самопроверка
const xs = Object.values(out).map((p) => p[0])
const ys = Object.values(out).map((p) => p[1])
assert.equal(Object.keys(out).length, data.nodes.length, "не все узлы размещены")
assert(Object.values(out).every((p) => Number.isFinite(p[0]) && Number.isFinite(p[1])), "нечисловые координаты")
const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys))
assert(span > 10, "раскладка схлопнулась")

const kept = Object.keys(old).filter((id) => out[id])
if (kept.length) {
  const shift = kept.reduce((s, id) => s + Math.hypot(out[id][0] - old[id][0], out[id][1] - old[id][1]), 0) / kept.length
  console.log(`средний сдвиг узла: ${((shift / span) * 100).toFixed(1)}% размера карты`)
}
fs.writeFileSync(OUT, JSON.stringify(out, Object.keys(out).sort(), 0).replace(/\],"/g, '],\n"') + "\n")
console.log(`узлов: ${Object.keys(out).length}, размер карты: ${span.toFixed(0)}`)
