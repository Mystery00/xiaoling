import type { PluginTheme, PluginThemeContribution } from "@getpaseo/plugin";

export const themes = [
  {
    id: "night", name: "小零 · 夜班列车", appearance: "dark",
    colors: {
      background: "#111b2c", foreground: "#f4f3ef", raised: "#202e43",
      control: "#293a50", border: "#38495f", accent: "#a7e1c9",
      mutedForeground: "#c1ccd8", foregroundExtraMuted: "#9cacbf", ring: "#6fc9b1",
      sidebar: "#162235", sidebarHover: "#21344a", sidebarSelected: "#284550",
      surface3: "#2e4558", surface4: "#435b71",
    },
  },
  {
    id: "sunset", name: "小零 · 落日站台", appearance: "light",
    colors: {
      background: "#f8faf6", foreground: "#222c3c", raised: "#fffcf6",
      control: "#e9f1ef", border: "#c9d9d5", accent: "#176955",
      mutedForeground: "#475862", foregroundExtraMuted: "#586b71", ring: "#278671",
      sidebar: "#edf4f1", sidebarHover: "#e2eeea", sidebarSelected: "#cce6df",
      surface3: "#dcedea", surface4: "#c4dcd6",
    },
  }
] as const satisfies readonly PluginThemeContribution[];

export function activeTheme(theme: PluginTheme) {
  return themes.find(({colors}) =>
    theme.colors.surface0.toLowerCase() === colors.background &&
    theme.colors.accent.toLowerCase() === colors.accent);
}
