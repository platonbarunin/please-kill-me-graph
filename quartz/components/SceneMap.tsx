// проект: «Карта сцены» — контейнер и контролы; сама карта — отдельный бандл static/scenemap.js (scripts/map/app.ts)
import { pathToRoot } from "../util/path"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
// @ts-ignore
import script from "./scripts/scenemap.inline"
import style from "./styles/scenemap.scss"

const TYPES: [string, string][] = [
  ["bands", "группы"],
  ["labels", "лейблы"],
  ["magazines", "журналы"],
  ["clubs", "клубы и места"],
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
        <fieldset class="scene-map-types">
          <legend>Показать</legend>
          {TYPES.map(([t, title]) => (
            <label>
              <input type="checkbox" value={t} checked />
              <span class="dot" style={`--dot: var(--node-${t})`}></span>
              {title}
            </label>
          ))}
        </fieldset>
      </div>
      <div class="scene-map-canvas" role="img" aria-label="Карта сцены: граф людей, групп и мест"></div>
      <p class="scene-map-hint">Нажмите на точку, чтобы увидеть все её связи; двойной клик открывает карточку. Точки можно перетаскивать. Линии — кто где состоит, упоминания в книге видны у выбранной точки.</p>
    </div>
  )
}

SceneMap.afterDOMLoaded = script
SceneMap.css = style
export default (() => SceneMap) satisfies QuartzComponentConstructor
