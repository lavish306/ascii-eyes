"use client";
import {useEffect,useRef} from "react";
import grids from "./portrait.json";

// A short typesetting study, independent of the server's progress meter.
export default function Eye(){
  const ref=useRef<HTMLCanvasElement>(null);
  useEffect(()=>{
    const canvas=ref.current!,ctx=canvas.getContext("2d")!;
    const motion=matchMedia("(prefers-reduced-motion: reduce)");
    const letters=" .:,-~+=*ox%&#@$";
    const atlas=document.createElement("canvas");
    atlas.width=16*32;atlas.height=40;
    const pen=atlas.getContext("2d")!;
    pen.textBaseline="middle";pen.textAlign="center";
    for(let n=1;n<=15;n++){
      pen.font=`${n>10?800:500} 31px monospace`;
      pen.fillStyle=n>12?"#251417":"#741421";
      pen.globalAlpha=Math.min(1,.14+n*.065);
      pen.fillText(letters[n],32*n+16,20);
    }
    const rows=grids.compact;
    const marks=rows.slice(7,34).flatMap((row,j)=>[...row].map((code,i)=>{
      const seed=(31*i+79*j+i*j*17)%101/101;
      const edge=Math.min(1,(j+1)/5,(27-j)/5);
      return {x:18*i+16,y:26*j+20,n:Math.round(parseInt(code,16)*edge),
        dx:110*Math.sin(16*seed),dy:85*Math.cos(29*seed),delay:seed*.46+Math.abs(i-39)/155}
    })).filter(p=>p.n>0);
    let visible=false,elapsed=0,last=0,id=0;
    function draw(now:number){
      if(last&&now-last<40){id=requestAnimationFrame(draw);return}
      if(last)elapsed+=Math.min(80,now-last);
      last=now;
      const t=motion.matches?4.5:elapsed/1000;
      ctx.clearRect(0,0,canvas.width,canvas.height);
      for(const m of marks){
        const u=Math.max(0,Math.min(1,(t-m.delay)/1.35));
        const distance=(1-u)**3;
        const drift=Math.max(0,(t-2.1)/2.4);
        ctx.globalAlpha=.18+.82*Math.min(1,u*3);
        ctx.drawImage(atlas,32*m.n,0,32,40,m.x-16+m.dx*distance,
          m.y-20+m.dy*distance+Math.sin(drift*Math.PI)*4*Math.sin(m.x/160+drift*5),32,40)
      }
      if(t<4.5)id=requestAnimationFrame(draw)
    }
    function sync(){
      cancelAnimationFrame(id);last=0;
      if(visible&&!document.hidden)draw(performance.now())
    }
    const observer=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;sync()});
    observer.observe(canvas);
    motion.addEventListener("change",sync);document.addEventListener("visibilitychange",sync);
    return ()=>{
      cancelAnimationFrame(id);observer.disconnect();
      motion.removeEventListener("change",sync);document.removeEventListener("visibilitychange",sync)
    }
  },[]);
  return <canvas width="1418" height="716" aria-hidden="true" ref={ref}/>;
}
