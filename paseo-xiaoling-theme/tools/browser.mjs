import { chromium } from "playwright-core";
import { build } from "esbuild";
import { existsSync, readdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { readFile, writeFile } from "node:fs/promises";

export async function launch() {
  if (existsSync(chromium.executablePath())) return chromium.launch({headless:true});
  const dir = join(process.env.LOCALAPPDATA ?? "", "ms-playwright");
  if (existsSync(dir)) {
    for (const name of readdirSync(dir).sort().reverse()) {
      const exe = join(dir, name, "chrome-headless-shell-win64/chrome-headless-shell.exe");
      if (name.startsWith("chromium_headless_shell") && existsSync(exe)) {
        return chromium.launch({executablePath:exe, headless:true});
      }
    }
  }
  return chromium.launch({channel:"chrome",headless:true});
}

// 预览和自动化测试直接编译插件入口。只有宿主框架、示例数据和设置组件使用替身。
export async function bundle() {
  const result = await build({
    entryPoints:["tools/preview.jsx"],platform:"browser",bundle:true,write:false,format:"iife",
    minify:true,jsx:"automatic",mainFields:["module","main"],
    define:{"process.env.NODE_ENV":'"production"',"__DEV__":"false"},
    alias:{"react-native":"react-native-web","@getpaseo/plugin/client/ui":resolve("tools/controls.jsx")},
  });
  const html = (await readFile("tools/preview.html","utf8")).replace("<!-- 预览脚本 -->",
    () => "<script>"+result.outputFiles[0].text.replaceAll("</script","<\\/script")+"</script>");
  await writeFile("previews/小零主题预览.html",html);
  return html;
}
