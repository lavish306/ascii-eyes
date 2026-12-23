import {expect,test} from "@playwright/test";

// Isolated HTTPS production-mode test server, fresh storage, no worker.
test("server cooldown survives cancellation, tab changes and reload",async({browser})=>{
  test.skip(!process.env.TEST_LOCAL_COOLDOWN,"requires a fresh local spool on port 8020");
  const context=await browser.newContext({
    baseURL:"https://127.0.0.1:8020",ignoreHTTPSErrors:true,hasTouch:true,viewport:{width:390,height:844}
  });
  try{
    const first=await context.newPage(),second=await context.newPage();
    await Promise.all([first.goto("/"),second.goto("/")]);
    await expect(second.locator(".pick")).toBeEnabled();
    await expect(first.getByRole("switch")).toBeDisabled();
    for(let i=0;i<2;i++){
      const admitted=await context.request.post("/api/jobs",{
        headers:{Authorization:"Bearer "+String(i+1).repeat(64),"Content-Type":"image/jpeg"},
        data:Buffer.from([255,216,255])
      });
      expect(admitted.status()).toBe(202);
      expect((await (await context.request.get("/api/config")).json()).retry).toBe(0)
    }
    await first.locator("input").setInputFiles({
      name:"fixture.jpg",mimeType:"image/jpeg",buffer:Buffer.from([255,216,255])
    });
    await first.getByText("Create Video").tap();
    await expect(second.locator(".limit")).toContainText("15 minutes");
    await first.getByText("Cancel").tap();
    await expect(first.locator(".pick")).toBeEnabled();
    await second.reload();
    const timer=second.getByRole("timer");
    await expect(timer).toContainText("min");
    await expect(timer).not.toHaveText(await timer.textContent()||"");
    const config=await (await context.request.get("/api/config")).json();
    expect(config.retry).toBeGreaterThan(850);
    expect(config.retry).toBeLessThanOrEqual(900);
    await second.getByLabel("Menu").tap();
    await second.getByText("Photo Guide").tap();
    await expect(second.locator(".examples img")).toHaveCount(5);
  }finally{await context.close()}
});
