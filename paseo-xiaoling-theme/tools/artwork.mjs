import sharp from "sharp";
import {readFile,writeFile} from "node:fs/promises";
import {existsSync} from "node:fs";

const source = "../salt-xiaoling-theme/src/main/resources/art/";
const names = { night:"background-dark", sunset:"background-light", peek:"cover-peek" };
const uri = data => "data:image/webp;base64," + data.toString("base64");
const art={};
for (const [id, file] of Object.entries(names)) {
  const dest = "assets/"+id+".webp";
  // 首次从本地 SPW 主题导入，之后可用随项目保存的素材独立构建。
  if (!existsSync(dest) || process.argv.includes("--refresh")) {
    await sharp(source+file+".png").resize(id==="peek"?256:1536).webp({quality:id==="peek"?94:89}).toFile(dest);
  }
  art[id]=uri(await readFile(dest));
}
await sharp("design/icon-master.png").resize(256).png().toFile("assets/icon.png");
art.icon=uri(await sharp("assets/icon.png").resize(112).webp({quality:95}).toBuffer());
// 按图集的实际边界拆分，不把相邻图案的边缘带入小尺寸图标。
const regions={
  panels:[58,113,419,383], search:[489,70,837,414], plus:[938,76,1278,413], settings:[1378,67,1721,420],
  folder:[48,506,418,828], calendar:[483,485,849,852], archive:[923,521,1293,822], help:[1375,487,1724,843]
};
const icons={};
for (const [id,[x,y,r,b]] of Object.entries(regions)) {
  const data=await sharp("design/controls-master.png")
    .extract({left:x-5,top:y-5,width:r-x+11,height:b-y+11})
    .resize(80,80,{fit:"contain",background:"#00000000"})
    .webp({lossless:true}).toBuffer();
  icons[id]=uri(data);
}
const code="// 由 tools/artwork.mjs 生成，图片内嵌，运行时无须访问磁盘或网络。\n"+
  "export const art = "+JSON.stringify(art,null,2)+" as const;\n"+
  "export const icons = "+JSON.stringify(icons,null,2)+" as const;\n";
await writeFile("client/art.ts",code);
console.log("Artwork encoded:",Buffer.byteLength(code),"bytes");
