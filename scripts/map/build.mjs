// Сборка бандла карты → quartz/static/scenemap.js и проверка веса страницы карты (≤ 1 МБ: бандл + данные).
import fs from "node:fs"
import { build } from "esbuild"

const OUT = "quartz/static/scenemap.js"
const DATA = "quartz/static/scene-map.json"
await build({ entryPoints: ["scripts/map/app.ts"], bundle: true, minify: true, format: "iife", target: "es2020", outfile: OUT, logLevel: "warning" })
const js = fs.statSync(OUT).size
const data = fs.existsSync(DATA) ? fs.statSync(DATA).size : 0
console.log(`бандл ${(js / 1024).toFixed(0)} КБ, данные ${(data / 1024).toFixed(0)} КБ`)
if (!data) throw new Error(`нет ${DATA}: сначала .venv/bin/python -I scripts/map_data.py site`)
if (js + data > 1024 * 1024) throw new Error("карта тяжелее 1 МБ")
