// 仅渲染项目内的离线样张，使用一次性的无头浏览器上下文。
const { chromium } = require('@playwright/test');
const { pathToFileURL, fileURLToPath } = require('node:url');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const dir = path.resolve(__dirname, '..');
const demo = pathToFileURL(path.join(dir, 'release', '预览与安装.html')).href;
const previews=path.join(dir, 'previews');
fs.mkdirSync(previews,{recursive:true});
const errors=[];
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});
 try {
  const page=await browser.newPage({viewport:{width:1480,height:872},offline:true,deviceScaleFactor:2});
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
  page.on('request',req=>{if(!req.url().startsWith('file:')&&!req.url().startsWith('data:'))errors.push('Unexpected network request')});
  await page.goto(demo);
  const capture=async(name)=>{
   await page.waitForLoadState("load");
   await page.evaluate(async()=>{
    await document.fonts.ready;
    await Promise.all([...document.querySelectorAll('.wall,.portrait')].map(el=>{
     const img=new Image();img.src=getComputedStyle(el).backgroundImage.slice(5,-2);return img.decode();
    }));
   });
   await page.screenshot({path:path.join(previews,name+'.png'),fullPage:true});
   if(name==='日夜对照')await page.screenshot({path:path.join(dir,'release','日夜对照.jpg'),quality:93,fullPage:true});
  };
  for(const [mode,label] of [['split','日夜对照'],['light','晴空来信'],['dark','月下回信']]){
   await page.locator('button[data-mode='+mode+']').click();
   await capture(label);
   assert.equal(await page.locator('.wall .bubble:visible').count(),6);
  }
  await page.locator('button[data-mode=split]').click();
  await page.locator('#install').click();
  for(const system of ['Desktop','Android','iOS','壁纸']){
   await page.locator('button[data-system="'+system+'"]').click();
   const urls=await page.locator('.links a').evaluateAll(el=>el.map(a=>a.href));
   assert.equal(urls.length,system==='壁纸'?4:2);
   for(const url of urls)assert.ok(fs.statSync(fileURLToPath(url)).size>0);
  }
  await page.keyboard.press('Escape');
  for(const [width,height] of [[1480,872],[1366,768],[1024,768],[860,780],[768,970],[600,940],[390,844],[320,700]]){
   await page.setViewportSize({width,height});
   await page.locator('#install').click();
   await page.locator('button[data-system="iOS"]').click();
   if(await page.locator('dialog').evaluate(el=>el.scrollWidth>el.clientWidth+1))errors.push('guide width '+width);
   await page.locator('.plain').click();
   for(const amount of ['none','normal','busy']){
    await page.locator('button[data-amount='+amount+']').click();
    const problems=await page.evaluate(()=>{
     const result=[];
     if(document.body.scrollWidth>window.innerWidth)result.push('page width');
     for(const s of document.querySelectorAll('.surface')){
      const wall=s.querySelector('.wall');
      if(wall.scrollHeight>wall.clientHeight+1)result.push('wall height');
      const items=[...wall.querySelectorAll('.bubble')].filter(e=>e.offsetHeight);
      const date=wall.querySelector('.date');
      if(items.length&&date.getBoundingClientRect().bottom>items[0].getBoundingClientRect().top)result.push(s.id+' messages overlap the date');
     }
     return result;
    });
    if(problems.length)errors.push({width,amount,problems});
    if(width===390&&amount==='normal')await capture('窄屏预览');
    if(width===1480&&amount==='busy')await capture('多条消息');
   }
  }
  console.log(JSON.stringify({errors,viewports:8,downloads:10}));
  assert.equal(errors.length,0);
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
