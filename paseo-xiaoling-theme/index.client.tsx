import type { PluginClientContext } from "@getpaseo/plugin/client";
import { themes } from "./client/palettes";
import { Avatar, Settings, Shortcut } from "./client/settings";
import { apply } from "./client/web";

export default function contribute(client: PluginClientContext) {
  for (const theme of themes) client.addTheme(theme);
  const open = () => client.openSettings("appearance");
  client.addSettingsScreen({
    id: "appearance", title: "零点调频", icon: Avatar, Component: Settings
  });
  client.addCommandCenterItem({
    id: "customize", context: "global", title: "小零 · 主题设置", icon: Avatar,
    keywords: ["零点调频", "夜班列车", "落日站台", "xiaoling", "theme"],
    onSelect: ({openSettings}) => openSettings("appearance"),
  });
  client.addSidebarFooterItem({
    id: "companion", title: "小零 · 主题设置",
    Component: ({theme}) => <Shortcut theme={theme} open={open}/>
  });
  return apply();
}
