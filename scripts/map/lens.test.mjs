// node --test scripts/map/lens.test.mjs  (Node ≥ 23 сам снимает типы с .ts)
import { test } from "node:test"
import assert from "node:assert/strict"
import { view } from "./lens.ts"

const types = new Map([
  ["CBGB", "clubs"], ["Max's", "clubs"], ["Ramones", "bands"], ["Television", "bands"], ["Sire", "labels"],
  ["Ди Ди", "people"], ["Хелл", "people"], ["Хилли", "people"], ["Тихоня", "people"],
])
const E = (s, t, kind, w = 0) => ({ key: `${s}|${t}`, s, t, kind, w })
const edges = [
  E("Хилли", "CBGB", "member"),
  E("Хелл", "CBGB", "mention", 5),
  E("Ди Ди", "CBGB", "mention", 1),
  E("Ди Ди", "Ramones", "member"),
  E("Хелл", "Television", "member"),
  E("Ramones", "Sire", "member"),
  E("Ди Ди", "Хелл", "mention", 9),
  E("Тихоня", "Ramones", "member"),
]

test("клубы: клубы, их люди (участники и упоминающие ≥ minW) и группы этих людей", () => {
  const v = view(types, edges, "clubs", 3)
  assert.deepEqual([...v.nodes].sort(), ["CBGB", "Max's", "Television", "Хелл", "Хилли"].sort())
  assert(v.edges.has("Хелл|Television"))
  assert(!v.edges.has("Ди Ди|Хелл"), "связи человек—человек в режиме объединений не видны")
})

test("ползунок впускает слабо связанных", () => {
  const v = view(types, edges, "clubs", 1)
  assert(v.nodes.has("Ди Ди") && v.nodes.has("Ramones"))
})

test("группы: группы, участники и лейблы (а не другие группы участников)", () => {
  const v = view(types, edges, "bands", 3)
  assert.deepEqual([...v.nodes].sort(), ["Ramones", "Television", "Ди Ди", "Тихоня", "Хелл"].sort())
})

test("всё: все узлы, участие всегда, упоминания от порога", () => {
  const v = view(types, edges, "all", 3)
  assert.equal(v.nodes.size, types.size)
  assert(v.edges.has("Хилли|CBGB") && v.edges.has("Хелл|CBGB") && !v.edges.has("Ди Ди|CBGB"))
})
