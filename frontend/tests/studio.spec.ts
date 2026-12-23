import {expect,test} from "@playwright/test";
import {existsSync,readFileSync} from "node:fs";
import type {Page} from "@playwright/test";

async function chooseSilent(page:Page){
  const control=page.getByRole("switch");
  const config=await (await page.request.get("/api/config")).json();
  if(config.music){
    await expect(control).toBeEnabled();
    await expect(control).toHaveAttribute("aria-checked","true");
    await control.click();
  }else{
    await expect(control).toBeDisabled();
    await expect(page.getByText("Silent export")).toBeVisible();
  }
  await expect(control).toHaveAttribute("aria-checked","false");
}

for(const [width,height] of [[1920,1080],[1671,941],[1440,900],[1366,768],[1280,720],[800,490],[768,1024],[430,932],[390,844],[360,800],[320,640]]){
  test(`upload at ${width} x ${height}`,async({page})=>{
    await page.setViewportSize({width,height});
    await page.goto("/");
    await expect(page.locator(".pick")).toBeEnabled();
    await page.evaluate(()=>document.fonts.ready);
    await expect(page.locator(".pick")).toBeInViewport();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await page.screenshot({path:`../runtime/ui-${width}.png`,fullPage:true,animations:"disabled"});
    await page.getByText("Private processing").focus();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await chooseSilent(page);
    if(width<=740)await page.getByLabel("Menu").click();
    await page.getByRole("link",{name:"About"}).click();
    await expect(page.getByRole("heading",{name:"About ASCII EYES"})).toBeVisible();
    await page.evaluate(()=>document.fonts.ready);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    if(width<=740)await page.getByLabel("Menu").click();
    await page.getByRole("link",{name:"Photo Guide"}).click();
    await expect(page.locator(".examples img")).toHaveCount(5);
    await expect(page.locator(".examples small")).toHaveText(["Good","Good","Not ideal","Not ideal","Not ideal"]);
    await expect(page.locator(".examples strong")).toHaveText(["Clear front-facing portrait","Sharp eye close-up","Too much side angle","Heavy shadows","Out of focus"]);
    await expect(page.locator(".good .lucide-check")).toHaveCount(2);
    await expect(page.locator(".avoid .lucide-x")).toHaveCount(3);
    for(let i=0;i<5;i++){
      const img=page.locator(".examples img").nth(i);
      await expect(img).toHaveAttribute("src",`/guide-${i}.jpg`);
      expect(await img.evaluate(async (im:HTMLImageElement)=>{
        await im.decode();
        const r=im.getBoundingClientRect(),badge=im.nextElementSibling!.getBoundingClientRect();
        return im.naturalWidth===1122&&im.naturalHeight===1402&&Math.abs(r.width/r.height-1122/1402)<.01&&
          badge.left>r.left&&badge.left-r.left<18&&badge.bottom<r.bottom&&r.bottom-badge.bottom<18
      })).toBe(true)
    }
    await page.screenshot({path:`../runtime/guide-${width}.png`,fullPage:true});
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  });
}

test("reduced motion, corrupt photo and unsupported format",async({page})=>{
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.goto("/");
  await expect(page.locator(".pick")).toBeEnabled();
  await expect(page.locator(".pause")).toBeHidden();
  await page.locator("input").setInputFiles({name:"x.gif",mimeType:"image/gif",buffer:Buffer.from("gif")});
  await expect(page.getByRole("main").getByRole("alert")).toContainText("JPG");
  await page.locator("input").setInputFiles({name:"x.jpg",mimeType:"image/jpeg",buffer:Buffer.from([255,216,255,0])});
  await page.getByText("Create Video").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("read",{timeout:30000});
});

test("real upload, reconnect, reload, playback and download retry",async({page})=>{
  const root="../runtime/private-reference/";
  test.skip(!existsSync(root+"original.jpg")||!existsSync(root+"refined.mp4"),"private media absent");
  test.setTimeout(520000);
  await page.setViewportSize({width:390,height:844});
  await page.goto("/");
  await expect(page.locator(".pick")).toBeEnabled();
  await page.route("**/api/jobs/*",route=>route.abort(),{times:1});
  await page.locator("input").setInputFiles(root+"original.jpg");
  await expect(page.getByAltText("Selected photograph")).toBeVisible();
  await page.getByText("Create Video").click();
  await expect(page.getByRole("status")).toContainText("reconnect");
  await expect(page.getByRole("status")).toContainText(/\d+ \/ 450 frames/,{timeout:45000});
  const meter=page.getByRole("progressbar",{name:"Frames rendered"});
  await expect(meter).toHaveAttribute("max","450");
  const initial=Number(await meter.getAttribute("value"));
  expect(initial).toBeGreaterThan(0);
  await expect.poll(async()=>Number(await meter.getAttribute("value")),{timeout:30000}).toBeGreaterThan(initial);
  await expect(page.locator("video")).toHaveCount(0);
  await page.mouse.move(160,300);
  await page.screenshot({path:"../runtime/ui-wait.png"});
  const sizes=[[1920,1080],[1440,900],[1366,768],[768,1024],[360,800],[390,844]];
  async function layouts(selector:string){
    for(const [width,height] of sizes){
      await page.setViewportSize({width,height});
      await expect(page.locator(selector)).toBeVisible();
      expect(await page.locator(selector).evaluate(el=>{
        const r=el.getBoundingClientRect();
        return r.left>=-1&&r.right<=innerWidth+1&&document.documentElement.scrollWidth<=innerWidth
      })).toBe(true);
      await page.screenshot({path:`../runtime/${selector.replace(/\W/g,"")}-${width}.png`,fullPage:true});
    }
  }
  await layouts(".wait button");
  await page.reload();
  await expect(page.getByRole("heading",{name:/Creating your/})).toBeVisible();
  await expect(page.locator("video, main [role=alert]")).toBeVisible({timeout:430000});
  await expect(page.locator("video")).toBeVisible();
  await page.locator("video").evaluate(async (v:HTMLVideoElement)=>{v.muted=true;await v.play()});
  await expect.poll(()=>page.locator("video").evaluate((v:HTMLVideoElement)=>v.currentTime)).toBeGreaterThan(.1);
  await page.screenshot({path:"../runtime/ui-ready.png"});
  await layouts("video");
  await page.route("**/api/media/*/download?*",route=>route.abort(),{times:1});
  const video=page.locator("video");
  expect(await video.evaluate((v:HTMLVideoElement)=>v.duration)).toBeCloseTo(15,1);
  const preview=await page.request.get((await video.getAttribute("src"))!);
  expect(preview.headers()["content-type"]).toBe("video/mp4");
  if(process.env.EYES_QA_MOVIE)
    expect((await preview.body()).equals(readFileSync(process.env.EYES_QA_MOVIE))).toBe(true);
  await page.getByText("Download Video").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("again");
  const saved=page.waitForEvent("download");
  await page.getByText("Download Video").click();
  const dl=await saved;
  expect(readFileSync(await dl.path()).equals(await preview.body())).toBe(true);
  await page.getByText("Create Another").click();
  await expect(page.locator(".pick")).toBeEnabled();
  expect((await page.request.get(preview.url())).ok()).toBe(false);
});

test("copy the guide prompt",async({page,context})=>{
  await context.grantPermissions(["clipboard-read","clipboard-write"]);
  await page.goto("/guide/");
  await page.getByText("Copy prompt").click();
  await expect(page.getByRole("status")).toContainText("copied");
  expect(await page.evaluate(()=>navigator.clipboard.readText())).toBe(await page.locator(".prompt").textContent());
});

test("drop, remove, replace, silent submission and cancellation",async({page})=>{
  await page.goto("/");
  await expect(page.locator(".pick")).toBeEnabled();
  await page.locator(".drop").evaluate(el=>{
    const dt=new DataTransfer();
    dt.items.add(new File(["sample"],"drop.jpg",{type:"image/jpeg"}));
    el.dispatchEvent(new DragEvent("drop",{dataTransfer:dt,bubbles:true}))
  });
  await page.getByText("Remove").click();
  await expect(page.getByText("Create Video")).toHaveCount(0);
  await page.locator("input").setInputFiles({name:"photo.png",mimeType:"image/png",buffer:Buffer.from("png")});
  const chooser=page.waitForEvent("filechooser");
  await page.getByRole("button",{name:"Replace"}).click();
  await (await chooser).setFiles({name:"a.jpg",mimeType:"image/jpeg",buffer:Buffer.from([255,216,255,1])});
  await chooseSilent(page);
  const submit=page.waitForResponse("**/api/jobs?audio=false");
  await page.getByText("Create Video").click();
  expect((await submit).status()).toBe(202);
  await expect(page.getByRole("button",{name:/particles/i})).toHaveCount(0);
  await expect(page.locator(".wait canvas")).toBeVisible();
  const removed=page.waitForResponse(r=>r.request().method()==="DELETE");
  await page.getByText("Cancel").click();
  expect((await removed).status()).toBe(200);
  await expect(page.locator(".pick")).toBeEnabled();
});
