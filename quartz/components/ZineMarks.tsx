// проект: жёлтый маркер на случайной папке проводника — «кто-то провёл фломастером»; меняется при каждом переходе
import { QuartzComponent, QuartzComponentConstructor } from "./types"
// @ts-ignore
import script from "./scripts/zinemarks.inline"

const ZineMarks: QuartzComponent = () => null
ZineMarks.afterDOMLoaded = script
export default (() => ZineMarks) satisfies QuartzComponentConstructor
