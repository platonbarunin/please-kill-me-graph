// проект: «Карта сцены» — контейнер и контролы; сама карта — отдельный бандл static/scenemap.js (scripts/map/app.ts)
import { pathToRoot } from "../util/path"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
// @ts-ignore
import script from "./scripts/scenemap.inline"
import style from "./styles/scenemap.scss"

const LENSES: [string, string][] = [
  ["all", "всю сцену"],
  ["bands", "группы"],
  ["clubs", "клубы и места"],
  ["labels", "лейблы"],
  ["magazines", "журналы"],
]

const SceneMap: QuartzComponent = ({ fileData }: QuartzComponentProps) => {
  const root = pathToRoot(fileData.slug!)
  return (
    <div
      id="scene-map"
      class="scene-map"
      data-root={root}
      data-src={`${root}/static/scenemap.js`}
      data-data={`${root}/static/scene-map.json`}
    >
      <div class="scene-map-controls">
        <label class="scene-map-search">
          Найти
          <input type="search" list="scene-map-names" placeholder="Имя, группа, клуб" autocomplete="off" />
          <datalist id="scene-map-names"></datalist>
        </label>
        <fieldset class="scene-map-lens">
          <legend>Смотреть через</legend>
          {LENSES.map(([t, title], i) => (
            <label>
              <input type="radio" name="scene-map-lens" value={t} checked={i === 0} />
              {t !== "all" && <span class="dot" style={`--dot: var(--node-${t})`}></span>}
              {title}
            </label>
          ))}
        </fieldset>
        <label class="scene-map-strength">
          Упоминаний не меньше
          <input type="range" min="1" max="10" value="3" />
          <output>3</output>
        </label>
      </div>
      <div class="scene-map-canvas" role="img" aria-label="Карта сцены: граф людей, групп и мест"></div>
      <p class="scene-map-hint">Точку можно перетащить. Клик по точке открывает карточку, Esc сбрасывает выделение.</p>
    </div>
  )
}

SceneMap.afterDOMLoaded = script
SceneMap.css = style
export default (() => SceneMap) satisfies QuartzComponentConstructor
