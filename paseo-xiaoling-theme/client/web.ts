import { Platform } from "react-native";
import { art, icons } from "./art";
import { themes } from "./palettes";

// 桌面功能仅在这里访问浏览器。原生客户端仍可加载两套标准主题。
type Style = { textContent: string; remove(): void };
declare const document: {
  createElement(tag: "style"): Style;
  head: { appendChild(el: Style): void };
};
type Storage = { getItem(key: string): string | null; setItem(key: string, value: string): void };
declare const window: {
  localStorage: Storage;
  addEventListener(event: "storage", handler: (e: {key: string | null}) => void): void;
  removeEventListener(event: "storage", handler: (e: {key: string | null}) => void): void;
};
const isWeb = Platform.OS === "web" && typeof document !== "undefined";
const key = "paseo-xiaoling-theme.v1";
export type Options = { artwork: "full" | "soft" | "off"; peek: boolean; icons: boolean; shortcut: boolean };
export const defaults: Options = { artwork: "full", peek: true, icons: true, shortcut: true };

function read(): Options {
  if (isWeb) try {
    const raw = JSON.parse(window.localStorage.getItem(key) ?? "{}");
    return {
      artwork: raw.artwork === "soft" || raw.artwork === "off" ? raw.artwork : "full",
      peek: raw.peek !== false, icons: raw.icons !== false, shortcut: raw.shortcut !== false
    };
  } catch { /* 存储被禁用或旧版本设置损坏时使用默认值。 */ }
  return defaults;
}

const listeners = new Set<() => void>();
let current = read();
export const snapshot = () => current;
export function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
function update(value: Options) {
  current = value;
  for (const listener of listeners) listener();
}
export function change(patch: Partial<Options>) {
  if (!isWeb) return;
  update({ ...current, ...patch });
  try {
    window.localStorage.setItem(key, JSON.stringify(current));
  } catch { /* 存储被禁用时仅在当前窗口生效。 */ }
}

// 只匹配有固定含义的按钮。保留宿主的尺寸、命中区、悬停状态、角标和键盘焦点。
const targets: Record<keyof typeof icons, string[]> = {
  panels: ["menu-button"], search: ["sidebar-search"],
  plus: ["sidebar-global-new-workspace","workspace-new-tab-button","message-input-attach-button"],
  settings: ["sidebar-settings"], folder: ["sidebar-add-project","files-new-folder"],
  calendar: ["sidebar-schedules"], archive: ["sidebar-archived"], help: ["sidebar-help"]
};
function toolbar() {
  return (Object.keys(targets) as Array<keyof typeof icons>).map(id => {
    const list = targets[id].map(t => `[data-testid="${t}"]`).join(",");
    const svg = `:is(${list}) svg`;
    return `${svg} { background: url("${icons[id]}") center / contain no-repeat !important; }
      ${svg} > * { opacity: 0 !important; }`;
  }).join("\n");
}

// Unistyles 会在同一个插件主题类中切换不同色板。用两个颜色变量同时匹配，
// 由 CSS 引擎自动响应换肤，无需监视聊天节点、读取对话或轮询整个窗口。
function variables(options: Options) {
  return themes.map(({id, appearance, colors: c}) => `
    @container style(--colors-ring: ${c.ring}) and style(--colors-accent: ${c.accent}) {
      :root.plugin${appearance === "dark" ? "Dark" : "Light"} body {
        --xl-skin: xiaoling;
        --xl-paper: ${c.background};
        --xl-mint: ${c.accent};
        --xl-shadow: ${appearance === "dark" ? "#050e1e52" : "#39536c14"};
        --xl-tint: ${appearance === "dark" ? "#77dfc6" : "#187a69"};
        --xl-gold: ${appearance === "dark" ? "#fbc476" : "#e29148"};
        --xl-scene: ${options.artwork === "off" ? "none" : `url("${art[id]}")`};
        --xl-wash-strength: ${options.artwork === "soft" ? "94%" : "85%"};
        --xl-veil: ${options.artwork === "soft" ? "68%" : "7%"};
      }
    }`).join("\n");
}

const chat = '[data-testid="agent-chat-scroll"]';
const input = '[data-testid="message-input-root"]:not(:has([data-testid="composer-fullscreen"]))';
const artwork = `
  /* 仅给聊天滚动区的直接父级建立宽度参照。分屏和收起侧栏会自动重新计算。 */
  div:has(> ${chat}) { container-type: inline-size; }
  ${chat}, [data-testid="workspace-new-tab-panel"] > div:first-child,
  [data-testid="new-workspace-header"] + div,
  [data-testid="settings-detail-scroll-body"] {
    --xl-width: clamp(500px, calc(132cqw - 1070px), min(152vh, 95cqw));
    --xl-size: var(--xl-width) calc(var(--xl-width) * 2 / 3);
    --xl-edge: color-mix(in srgb, var(--xl-paper) var(--xl-veil), transparent);
    --xl-wash: color-mix(in srgb, var(--xl-paper) var(--xl-wash-strength), transparent);
    background-image:
      linear-gradient(to right, var(--xl-wash) calc(50% + 382px),
        var(--xl-edge) calc(50% + 526px)),
      linear-gradient(to right, var(--xl-paper), transparent 36%),
      linear-gradient(to bottom, var(--xl-paper), transparent 11%, transparent 68%, var(--xl-paper)),
      var(--xl-scene) !important;
    background-position: center, right 46%, right 46%, right 46% !important;
    background-repeat: no-repeat !important;
    background-size: 100% 100%, var(--xl-size), var(--xl-size), var(--xl-size) !important;
    background-attachment: scroll !important;
  }
  [data-testid="settings-detail-scroll-body"] {
    --xl-width: min(58vw, 113vh);
    --xl-edge: color-mix(in srgb,var(--xl-paper) max(63%,var(--xl-veil)),transparent);
  }
  [data-testid="new-workspace-header"] + div,
  [data-testid="workspace-new-tab-panel"] > div:first-child {
    --xl-width: min(69vw, 132vh);
  }
  /* 用独立的小幅景色点缀文件栏和设置导航，不覆盖文件名称或状态色。 */
  [data-testid="file-explorer-tree-scroll"], [data-testid="settings-sidebar-scroll-body"] {
    background-image: linear-gradient(to bottom, var(--xl-paper),
      color-mix(in srgb,var(--xl-paper) var(--xl-wash-strength),transparent)),var(--xl-scene) !important;
    background-size: 360px 240px !important;
    background-repeat: no-repeat !important;
    background-position: bottom right !important;
  }
`;

const accents = `
  [data-testid="workspace-tabs-row"], [data-testid="sidebar-footer"] {
    background-image: linear-gradient(100deg,
      color-mix(in srgb, var(--xl-tint) 7%, transparent), transparent 60%,
      color-mix(in srgb, var(--xl-gold) 4%, transparent)) !important;
  }
  [data-testid^="sidebar-workspace-row-"][aria-selected="true"] {
    box-shadow: inset 3px 0 var(--xl-mint) !important;
  }
  [data-testid^="workspace-tab-"][aria-selected="true"] {
    box-shadow: inset 0 -2px var(--xl-mint) !important;
  }
  ${input} > div > div > div:has([data-composer-input], [data-testid="agent-controls-toolbar"]) {
    border-color: color-mix(in srgb,var(--xl-mint) 46%,var(--xl-paper)) !important;
    box-shadow: 0 5px 20px var(--xl-shadow) !important;
    background-image: linear-gradient(105deg,color-mix(in srgb,var(--xl-tint) 4%,transparent),transparent 65%) !important;
  }
  ${input}:focus-within > div > div > div:has([data-composer-input], [data-testid="agent-controls-toolbar"]) {
    border-color: var(--xl-mint) !important;
  }
  [data-testid="command-center-panel"] {
    box-shadow: 0 14px 55px var(--xl-shadow), 0 0 0 1px color-mix(in srgb,var(--xl-mint) 45%,transparent) !important;
  }
`;

// 贴纸只占用输入区自留的上边距，不接收点击。低矮窗口和全屏编辑保留全部空间。
const companion = `
  @media (min-width: 760px) and (min-height: 640px) {
    ${input} {
      --xl-height: clamp(40px,5.8vh,68px);
      margin-top: calc(var(--xl-height) - 4px) !important;
    }
    ${input}::after {
      content: ""; pointer-events: none; user-select: none;
      position: absolute; z-index: 1; bottom: calc(100% - 5px); right: 5%;
      width: calc(var(--xl-height) * 1.22); height: var(--xl-height);
      background: url("${art.peek}") center bottom / contain no-repeat;
    }
  }
`;

function rules(options: Options) {
  return `${variables(options)}
   @media screen and (forced-colors: none) {
     @container style(--xl-skin: xiaoling) {
       ${accents}
       ${options.artwork !== "off" ? artwork : ""}
       ${options.peek ? companion : ""}
       ${options.icons ? toolbar() : ""}
     }
   }`;
}

export function apply() {
  if (!isWeb) return () => {};
  const sheet = document.createElement("style");
  const render = () => { sheet.textContent = rules(current); };
  const sync = (event: {key: string | null}) => {
    if (event.key === key || event.key === null) update(read());
  };
  render();
  document.head.appendChild(sheet);
  const unsubscribe = subscribe(render);
  window.addEventListener("storage", sync);
  return () => {
    unsubscribe();
    window.removeEventListener("storage", sync);
    sheet.remove();
  };
}

