// npm run map:test  (Node ≥ 23 сам снимает типы с .ts)
import { test } from "node:test"
import assert from "node:assert/strict"
import { view } from "./lens.ts"

const types = new Map([
  ["CBGB", "clubs"], ["Ramones", "bands"], ["Television", "bands"], ["Sire", "labels"],
  ["Ди Ди", "people"], ["Хелл", "people"], ["Хилли", "people"], ["Тихоня", "people"], ["Патти", "people"],
])
const E = (s, t, kind, w = 0) => ({ key: `${s}|${t}`, s, t, kind, w })
const edges = [
  E("Хилли", "CBGB", "member"),
  E("CBGB", "Хелл", "mention", 5), // упоминания хранятся без направления
  E("Ди Ди", "CBGB", "mention", 1),
  E("Ди Ди", "Ramones", "member"),
  E("Хелл", "Television", "member"),
  E("Ramones", "Sire", "member"),
  E("Патти", "Sire", "member"),
  E("Ди Ди", "Хелл", "mention", 9),
]
const all = new Set(["bands", "labels", "magazines", "clubs"])
const sorted = (s) => [...s].sort()

test("всё включено: все узлы, линии только участия", () => {
  const v = view(types, edges, all)
  assert.equal(v.nodes.size, types.size)
  assert.deepEqual(sorted(v.edges), sorted(["Хилли|CBGB", "Ди Ди|Ramones", "Хелл|Television", "Ramones|Sire", "Патти|Sire"]))
})

test("группы: только группы и их участники — без лейблов", () => {
  const v = view(types, edges, new Set(["bands"]))
  assert.deepEqual(sorted(v.nodes), sorted(["Ramones", "Television", "Ди Ди", "Хелл"]))
  assert(!v.edges.has("Ramones|Sire"))
})

test("лейблы: лейблы, их группы и сольные артисты — без участников групп", () => {
  const v = view(types, edges, new Set(["labels"]))
  assert.deepEqual(sorted(v.nodes), sorted(["Sire", "Ramones", "Патти"]))
})

test("клубы: владельцы и те, кто рассказывает о клубе ≥ 3 раз", () => {
  const v = view(types, edges, new Set(["clubs"]))
  assert.deepEqual(sorted(v.nodes), sorted(["CBGB", "Хилли", "Хелл"]))
  assert(!v.edges.has("Ди Ди|Хелл"), "связи человек—человек не показываются")
})
