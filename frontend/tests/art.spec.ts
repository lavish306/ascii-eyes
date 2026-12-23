import {test,expect} from "@playwright/test";

test("fast reversals sweep intermediate glyphs and recover",async({page})=>{
  await page.goto("/");
  await expect(page.locator(".pick")).toBeEnabled();
  const canvas=page.locator(".hero canvas");
  await canvas.scrollIntoViewIfNeeded();
  const result=await canvas.evaluate(async(c:HTMLCanvasElement)=>{
    const next=()=>new Promise<void>(done=>requestAnimationFrame(()=>done()));
    const read=()=>c.getContext("2d")!.getImageData(600,510,145,190).data;
    const box=c.getBoundingClientRect();
    await document.fonts.ready;
    await next();await next();
    for(let i=0;i<30&&!read().some(Boolean);i++)await next();
    const original=read();
    if(!original.some(Boolean))throw new Error("Artwork was empty before the sweep");
    for(const u of [.08,.91,.09]){
      c.dispatchEvent(new PointerEvent("pointermove",{isPrimary:true,pointerType:"mouse",
        clientX:box.left+box.width*u,clientY:box.top+box.height*.54}))
    }
    await next();
    const changed=read().some((v,i)=>v!==original[i]);
    c.dispatchEvent(new PointerEvent("pointerleave"));
    for(let i=0;i<100;i++)await next();
    return {changed,recovered:read().every((v,j)=>v===original[j])}
  });
  expect(result).toEqual({changed:true,recovered:true});
  await canvas.hover({position:{x:50,y:100}});
  const r=(await canvas.boundingBox())!;
  await page.mouse.move(r.x+r.width*.75,r.y+r.height*.5,{steps:25});
  await expect(page.locator(".repo")).toHaveAttribute("href",process.env.NEXT_PUBLIC_REPO||"https://github.com/lavish306/ascii-eyes");
  await expect(page.locator('meta[name="theme-color"]')).toHaveAttribute("content","#741421")
});

test("feedback dialog keeps drafts on failure and confirms success",async({page})=>{
  await page.setViewportSize({width:360,height:800});
  await page.route("**/api/config",async route=>{
    const response=await route.fetch();
    await route.fulfill({response,json:{...await response.json(),feedback:true}})
  });
  let attempts=0;
  await page.route("**/api/feedback",route=>route.fulfill(++attempts===1?
    {status:503,json:{error:{message:"Try later"}}}:{json:{sent:true}}));
  await page.goto("/");
  await page.getByText("I’d love to hear from you.").click();
  await page.getByRole("button",{name:"Send message"}).click();
  expect(attempts).toBe(0);
  await page.getByLabel("Message",{exact:true}).fill("I have a question.");
  await page.getByRole("button",{name:"Send message"}).click();
  await expect(page.getByRole("dialog").getByRole("alert")).toContainText("Try later");
  await expect(page.getByLabel("Message",{exact:true})).toHaveValue("I have a question.");
  await page.screenshot({path:"../runtime/feedback-mobile.png"});
  await page.getByRole("button",{name:"Send message"}).click();
  await expect(page.getByRole("status")).toContainText("Your message was sent");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden()
});

test("processing glyphs assemble, settle and respect reduced motion",async({page})=>{
  await page.addInitScript(()=>sessionStorage.setItem("eyes",JSON.stringify({id:"a".repeat(32),key:"b".repeat(64)})));
  await page.route("**/api/jobs/*",route=>route.fulfill({json:{stage:"rendering",state:"running",frames:65}}));
  await page.goto("/");
  await expect(page.getByRole("status")).toContainText("65 / 450 frames");
  const canvas=page.locator(".wait canvas");
  const hash=()=>canvas.evaluate((c:HTMLCanvasElement)=>{
    const pixels=c.getContext("2d")!.getImageData(0,0,c.width,c.height).data;
    let value=0;
    for(let i=3;i<pixels.length;i+=64)value=(value*31+pixels[i])|0;
    return value
  });
  await expect.poll(hash).not.toEqual(0);
  const initial=await hash();
  await expect.poll(hash).not.toEqual(initial);
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.evaluate(()=>new Promise<void>(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
  const fixed=await hash();
  expect(fixed).not.toEqual(initial);
  await page.setViewportSize({width:360,height:800});
  await expect(canvas).toBeInViewport();
  expect(await hash()).toEqual(fixed);
  await expect(page.getByRole("progressbar")).toHaveAttribute("value","65");
  await expect(page.locator("video")).toHaveCount(0)
});

for(const touch of [false,true]){
  test(`ASCII displacement and return via ${touch?"touch":"mouse"}`,async({browser})=>{
    const page=await browser.newPage({baseURL:"http://127.0.0.1:8000",hasTouch:touch,
      viewport:touch?{width:360,height:800}:{width:1366,height:768}});
    const errors:string[]=[];
    page.on("pageerror",e=>errors.push(e.message));
    page.on("response",r=>{if(r.status()>=400)errors.push(r.url())});
    await page.goto("/");
    const canvas=page.locator(".hero canvas");
    const signature=()=>canvas.evaluate((c:HTMLCanvasElement)=>{
      const pixels=c.getContext("2d")!.getImageData(0,0,c.width,c.height).data;
      let hash=0;
      for(let i=3;i<pixels.length;i+=64)hash=(hash*31+pixels[i])|0;
      return hash
    });
    await expect.poll(signature).not.toBe(0);
    const base=await signature();
    const rect=(await canvas.boundingBox())!;
    const x=rect.x+rect.width*.26,y=rect.y+rect.height*.57;
    const session=await page.context().newCDPSession(page);
    if(touch)await session.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x,y}]});
    else await page.mouse.move(x,y);
    await expect.poll(signature).not.toBe(base);
    if(touch)await session.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
    else await page.mouse.move(1,1);
    await expect.poll(signature,{timeout:10000}).toBe(base);
    await page.emulateMedia({reducedMotion:"reduce"});
    await page.mouse.move(x,y);
    await page.evaluate(()=>new Promise<void>(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
    expect(await signature()).toBe(base);
    expect(errors).toEqual([]);
    await page.close()
  })
}

test("public social cards and canonical routes",async({page,request})=>{
  for(const route of ["/","/guide/","/about/"]){
    await page.goto(route);
    const url=new URL(route,process.env.NEXT_PUBLIC_SITE_URL||"http://127.0.0.1:8000").href;
    await expect(page.locator('link[rel=canonical]')).toHaveAttribute("href",url);
    for(const field of ["title","description","image","url"])
      await expect(page.locator(`meta[property="og:${field}"]`)).toHaveAttribute("content",/.+/);
    await expect(page.locator('meta[name="twitter:card"]')).toHaveAttribute("content","summary_large_image");
    const image=await page.locator('meta[property="og:image"]').getAttribute("content");
    const response=await request.get(new URL(image!).pathname);
    expect(response.headers()["content-type"]).toBe("image/jpeg");
    expect(await page.evaluate(async src=>{
      const img=new Image();img.src=src;await img.decode();return [img.width,img.height]
    },new URL(image!).pathname)).toEqual([1200,630]);
  }
});
