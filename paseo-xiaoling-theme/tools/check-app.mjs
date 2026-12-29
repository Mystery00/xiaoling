// 只读检查指定安装目录里的界面标记。不会启动 Paseo 或接触用户配置、聊天和凭据。
import { readdir,readFile } from "node:fs/promises";
import { join } from "node:path";
import assert from "node:assert/strict";
const root = process.argv[2] || process.env.PASEO_RESOURCES || "D:/Software/Paseo/resources";
const dir=join(root,"app-dist/_expo/static/js/web");
const paths=(await readdir(dir)).filter(n=>n.endsWith(".js"));
const client=await readFile("client/web.ts","utf8");
const targets=client.slice(client.indexOf("const targets:"),client.indexOf("function toolbar()"));
const markers=new Set([
  ...Array.from(client.matchAll(/data-testid\^?="([^"]+)"/g),m=>m[1]),
  ...Array.from(targets.matchAll(/"([a-z-]+)"/g),m=>m[1]),
  "pluginDark","pluginLight","data-composer-input","--colors-foreground-extra-muted"
]);
const missing=new Set(markers);
for (const file of paths){
  const code=await readFile(join(dir,file),"utf8");
  for(const marker of missing) if(code.includes(marker)) missing.delete(marker);
}
assert.deepEqual([...missing],[],"Paseo UI markers have changed. Review client/web.ts.");
console.log("PASS:",markers.size,"markers found in",paths.length,"Paseo frontend files.");
const files=(await readdir("client")).filter(f=>f!=="web.ts");
for (const file of [...files.map(f=>join("client",f)),"index.client.tsx"]){
  const src=await readFile(file,"utf8");
  assert.doesNotMatch(src,/document\.|window\.|localStorage|navigator\.|<(div|span|p|a|button|input|textarea|select|option|form|label|img|svg|path|canvas|video|audio|ul|ol|li|h[1-6]|table|thead|tbody|tr|td|th|section|article|header|footer|main|nav|aside|pre|code|strong|em|br|hr)[ />]|<\/[a-z]+>|className=|onClick=/,file);
}
console.log("PASS: Browser-specific code is isolated in client/web.ts.");
