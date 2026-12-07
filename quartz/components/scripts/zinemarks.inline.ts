// проводник строится своим скриптом асинхронно — ждём его (до 3 с), потом метим один случайный видимый пункт
document.addEventListener("nav", () => {
  let tries = 0
  const mark = () => {
    const box = document.querySelector<HTMLElement>(".explorer-content")
    const items = [...document.querySelectorAll<HTMLElement>(".explorer .folder-title, .explorer li > a")]
    if (!box || !items.length) return void (tries++ < 30 && setTimeout(mark, 100))
    const r = box.getBoundingClientRect()
    const visible = items.filter((el) => {
      const e = el.getBoundingClientRect()
      return e.height > 0 && e.top >= r.top && e.bottom <= Math.min(r.bottom, window.innerHeight) && !el.classList.contains("active")
    })
    const pool = visible.length ? visible : items
    document.querySelectorAll(".zine-mark").forEach((el) => el.classList.remove("zine-mark"))
    pool[Math.floor(Math.random() * pool.length)].classList.add("zine-mark")
  }
  setTimeout(mark, 150) // после того как проводник прокрутится к текущей странице
})
