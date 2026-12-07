import { QuartzConfig } from "./quartz/cfg"
import * as Plugin from "./quartz/plugins"

/**
 * Quartz 4 Configuration
 *
 * See https://quartz.jzhao.xyz/configuration for more information.
 */
const config: QuartzConfig = {
  configuration: {
    pageTitle: "Прошу, убей меня: кто есть кто",
    pageTitleSuffix: "",
    enableSPA: true,
    enablePopovers: true,
    analytics: null,
    locale: "ru-RU",
    // shortcut: заглушка, заменить при публикации
    baseUrl: "platonbarunin.github.io/please-kill-me-graph",
    ignorePatterns: ["private", "templates", ".obsidian"],
    defaultDateType: "modified",
    theme: {
      fontOrigin: "googleFonts",
      cdnCaching: true,
      typography: {
        header: "Oswald",
        body: "PT Serif",
        code: "PT Mono",
      },
      colors: {
        lightMode: {
          light: "#efefec",
          lightgray: "#d6d6d1",
          gray: "#8a8a85",
          darkgray: "#222222",
          dark: "#000000",
          secondary: "#b0005a",
          tertiary: "#1f5bd6",
          highlight: "rgba(176, 0, 90, 0.08)",
          textHighlight: "#fff20088",
        },
        darkMode: {
          light: "#121212",
          lightgray: "#33332f",
          gray: "#7d7d78",
          darkgray: "#e3e3de",
          dark: "#ffffff",
          secondary: "#ff5fa8",
          tertiary: "#7fa6ff",
          highlight: "rgba(255, 95, 168, 0.10)",
          textHighlight: "#b3aa0288",
        },
      },
    },
  },
  plugins: {
    transformers: [
      Plugin.FrontMatter(),
      Plugin.CreatedModifiedDate({
        priority: ["frontmatter", "git", "filesystem"],
      }),
      Plugin.SyntaxHighlighting({
        theme: {
          light: "github-light",
          dark: "github-dark",
        },
        keepBackground: false,
      }),
      Plugin.ObsidianFlavoredMarkdown({ enableInHtmlEmbed: false }),
      Plugin.GitHubFlavoredMarkdown(),
      Plugin.TableOfContents(),
      Plugin.CrawlLinks({ markdownLinkResolution: "shortest" }),
      Plugin.Description(),
      Plugin.Latex({ renderEngine: "katex" }),
    ],
    filters: [Plugin.RemoveDrafts()],
    emitters: [
      Plugin.AliasRedirects(),
      Plugin.ComponentResources(),
      Plugin.ContentPage(),
      Plugin.FolderPage(),
      Plugin.TagPage(),
      Plugin.ContentIndex({
        enableSiteMap: true,
        enableRSS: true,
      }),
      Plugin.Assets(),
      Plugin.Static(),
      Plugin.Favicon(),
      Plugin.NotFoundPage(),

    ],
  },
}

export default config
