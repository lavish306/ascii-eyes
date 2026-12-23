"use client";
import {useEffect,useRef} from "react";
import grids from "./portrait.json";

export default function Portrait(){
  const ref=useRef<HTMLCanvasElement>(null);
  useEffect(()=>{
    const canvas=ref.current!,ctx=canvas.getContext("2d")!;
    const reduced=matchMedia("(prefers-reduced-motion: reduce)");
    const palette=" .:,-~+ixou%&#@#";
    let dots:{x:number,y:number,ink:number,dx:number,dy:number}[]=[];
    let frame=0,visible=false,px=-500,py=-500;
    type Point={x:number,y:number};
    const path:Point[]=[];
    let last=0;
    const paper=document.createElement("canvas");
    const stamp=paper.getContext("2d")!;
    function layout(){
      const compact=canvas.clientWidth<510;
      const rows=compact?grids.compact:grids.wide;
      const width=canvas.width/rows[0].length,height=canvas.height/rows.length;
      paper.width=16*32;paper.height=36;
      stamp.textAlign="center";stamp.textBaseline="middle";
      for(let ink=1;ink<16;ink++){
        stamp.fillStyle=ink>12?"#191817":"#741421";
        stamp.globalAlpha=Math.min(1,.22+ink*.073);
        stamp.font=`${ink>8?800:500} ${width*1.65}px monospace`;
        stamp.fillText(palette[ink],ink*32+16,18);
      }
      dots=[];
      rows.forEach((row,j)=>[...row].forEach((code,i)=>{
        const ink=parseInt(code,16);
        if(ink)dots.push({ink,x:(i+.5)*width,y:(j+.5)*height,dx:0,dy:0});
      }));
      paint()
    }
    function schedule(){
      if(!frame&&visible&&!document.hidden&&!reduced.matches)frame=requestAnimationFrame(paint)
    }
    function paint(now=performance.now()){
      cancelAnimationFrame(frame);frame=0;
      const dt=Math.max(8,Math.min(32,now-last));last=now;
      const attack=1-Math.exp(-dt/25),release=1-Math.exp(-dt/88);
      const segments=path.slice(1).map((end,i)=>{
        const start=path[i],vx=end.x-start.x,vy=end.y-start.y;
        return {...start,vx,vy,inv:1/(vx*vx+vy*vy||1)}
      });
      path.length=0;
      if(px>=0)path.push({x:px,y:py});
      ctx.clearRect(0,0,canvas.width,canvas.height);
      let moving=false;
      for(const p of dots){
        let x=p.x-px,y=p.y-py,d2=x*x+y*y;
        // Sweep the path once per frame so a fast crossing also moves
        // glyphs between events. Use one bounded force, never a sum.
        for(const s of segments){
          const a=p.x-s.x,b=p.y-s.y;
          const u=Math.max(0,Math.min(1,(a*s.vx+b*s.vy)*s.inv));
          const rx=a-u*s.vx,ry=b-u*s.vy,r2=rx*rx+ry*ry;
          if(r2<d2){x=rx;y=ry;d2=r2}
        }
        const force=reduced.matches?0:Math.max(0,1-d2/24500)**2*.47;
        const dx=force*(x-y*.22)-p.dx,dy=force*(y+x*.22)-p.dy;
        if(!reduced.matches&&Math.abs(dx)+Math.abs(dy)>.08){
          const gain=force?attack:release;
          p.dx+=dx*gain;p.dy+=dy*gain;moving=true
        }else{p.dx=force*(x-y*.22);p.dy=force*(y+x*.22)}
        ctx.drawImage(paper,p.ink*32,0,32,36,Math.round(p.x+p.dx)-16,Math.round(p.y+p.dy)-18,32,36);
      }
      if(moving||segments.length)schedule()
    }
    function move(e:PointerEvent){
      if(reduced.matches||!visible||!e.isPrimary)return;
      const r=canvas.getBoundingClientRect();
      const events=e.getCoalescedEvents?.()||[];
      for(const sample of events.length?events:[e]){
        px=(sample.clientX-r.left)*canvas.width/r.width;py=(sample.clientY-r.top)*canvas.height/r.height;
        const prev=path.at(-1);
        if(prev&&Math.abs(prev.x-px)+Math.abs(prev.y-py)<5)continue;
        if(path.length>=9)path.splice(1,1);
        path.push({x:px,y:py})
      }
      schedule()
    }
    function leave(){px=py=-500;schedule()}
    function sync(){
      cancelAnimationFrame(frame);frame=0;px=py=-500;path.length=0;
      if(visible&&!document.hidden)paint()
    }
    const view=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;sync()});
    const size=new ResizeObserver(layout);
    view.observe(canvas);size.observe(canvas);
    canvas.onpointermove=canvas.onpointerdown=move;
    canvas.onpointerleave=canvas.onpointerup=canvas.onpointercancel=leave;
    document.addEventListener("visibilitychange",sync);reduced.addEventListener("change",sync);
    return ()=>{
      view.disconnect();size.disconnect();cancelAnimationFrame(frame);
      canvas.onpointermove=canvas.onpointerdown=canvas.onpointerleave=canvas.onpointerup=canvas.onpointercancel=null;
      document.removeEventListener("visibilitychange",sync);reduced.removeEventListener("change",sync)
    }
  },[]);
  return <canvas ref={ref} width="1344" height="1026" role="img" aria-label="Two eyes and brows drawn entirely in ASCII characters"/>
}
