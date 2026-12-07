import { PageLayout, SharedLayout } from "./quartz/cfg"
import * as Component from "./quartz/components"

// components shared across all pages
export const sharedPageComponents: SharedLayout = {
  head: Component.Head(),
  header: [],
  afterBody: [Component.ZineMarks()],
  footer: Component.Footer({
    links: {
      "Исходный код и данные": "https://github.com/", // shortcut: заменить на адрес репозитория при публикации
      "Лицензии": "https://creativecommons.org/licenses/by-sa/4.0/deed.ru",
    },
  }),
}

// components for pages that display a single page (e.g. a single note)
export const defaultContentPageLayout: PageLayout = {
  beforeBody: [
    Component.ConditionalRender({
      component: Component.Breadcrumbs({ rootName: "Главная" }),
      condition: (page) => page.fileData.slug !== "index",
    }),
    Component.ArticleTitle(),
    // проект: «Карта сцены» на своей странице
    Component.ConditionalRender({
      component: Component.SceneMap(),
      condition: (page) => page.fileData.slug === "karta",
    }),
  ],
  left: [
    Component.PageTitle(),
    Component.MobileOnly(Component.Spacer()),
    Component.Flex({
      components: [
        {
          Component: Component.Search(),
          grow: true,
        },
        { Component: Component.Darkmode() },
        { Component: Component.ReaderMode() },
      ],
    }),
    Component.Explorer({ filterFn: (node) => !["tags", "photos"].includes(node.slugSegment) }),
  ],
  right: [
    Component.ConditionalRender({
      component: Component.Graph({
        // проект: теги (people, bands…) как узлы только засоряют граф — цвет и так показывает тип
        localGraph: { depth: 1, focusOnHover: true, showTags: false, repelForce: 1.4, linkDistance: 55, fontSize: 0.5 },
        globalGraph: { showTags: false },
      }),
      condition: (page) => !["index", "karta"].includes(page.fileData.slug!),
    }),
  ],
}

// components for pages that display lists of pages  (e.g. tags or folders)
export const defaultListPageLayout: PageLayout = {
  beforeBody: [Component.Breadcrumbs({ rootName: "Главная" }), Component.ArticleTitle()],
  left: [
    Component.PageTitle(),
    Component.MobileOnly(Component.Spacer()),
    Component.Flex({
      components: [
        {
          Component: Component.Search(),
          grow: true,
        },
        { Component: Component.Darkmode() },
      ],
    }),
    Component.Explorer({ filterFn: (node) => !["tags", "photos"].includes(node.slugSegment) }),
  ],
  right: [],
}
