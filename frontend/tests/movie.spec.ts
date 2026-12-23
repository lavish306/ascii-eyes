import {test,expect} from "@playwright/test";
import {resolve} from "node:path";

test("continuous soundtrack through a complete browser playback",async({page})=>{
  test.skip(!process.env.EYES_QA_MOVIE,"requires the private assembled export");
  test.setTimeout(50000);
  // Fulfilled inside this browser context only. The file stays off the server.
  await page.route("**/qa-movie.mp4",route=>route.fulfill({
    path:resolve(process.env.EYES_QA_MOVIE!),contentType:"video/mp4"
  }));
  await page.goto("/");
  await page.evaluate(()=>{
    const button=document.createElement("button");
    button.id="listen";
    button.textContent="Playback test";
    document.body.prepend(button);
    button.onclick=()=>{
      const ctx=new AudioContext(),v=document.createElement("video");
      const analyser=ctx.createAnalyser();
      ctx.createMediaElementSource(v).connect(analyser).connect(ctx.destination);
      const samples=new Float32Array(analyser.fftSize);
      const peaks=Array(15).fill(0);
      const timer=setInterval(()=>{
        analyser.getFloatTimeDomainData(samples);
        const i=Math.floor(v.currentTime);
        if(i<15)peaks[i]=Math.max(peaks[i],...samples)
      },40);
      v.onended=()=>{
        clearInterval(timer);
        button.dataset.result=JSON.stringify({peaks,duration:v.duration,
          frames:v.getVideoPlaybackQuality().totalVideoFrames});
        void ctx.close()
      };
      v.src="/qa-movie.mp4";
      document.body.prepend(v);
      void ctx.resume();void v.play()
    }
  });
  const button=page.locator("#listen");
  await button.click();
  await expect(button).toHaveAttribute("data-result",/.+/,{timeout:35000});
  const result=JSON.parse((await button.getAttribute("data-result"))!);
  console.log(result);
  expect(result.duration).toBeCloseTo(15,2);
  expect(result.frames).toBe(450);
  expect(Math.min(...result.peaks)).toBeGreaterThan(.001);
});
