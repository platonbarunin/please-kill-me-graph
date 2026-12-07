// проект: грузит тяжёлый бандл карты только на странице карты (и после SPA-перехода на неё)
document.addEventListener("nav", () => {
  const el = document.getElementById("scene-map") as HTMLElement | null
  if (!el) return
  const w = window as any
  if (w.sceneMapInit) return w.sceneMapInit(el)
  const s = document.createElement("script")
  s.src = el.dataset.src!
  s.onload = () => w.sceneMapInit(el)
  document.head.append(s)
})
