"use client";
import {useEffect, useRef, useState} from "react";
import {ArrowDownToLine, ArrowRight, Music, Trash2, Zap, LockKeyhole, Upload, X} from "lucide-react";
import Portrait from "./Portrait";
import Eye from "./Eye";
import Feedback from "./Feedback";

const api=process.env.NEXT_PUBLIC_API || "";
const labels:Record<string,string>={
  uploading:"Sending photograph",queued:"Waiting in the queue",checking:"Checking photograph",
  detecting:"Finding eye details",composing:"Preparing the composition",animating:"Building animation frames",
  rendering:"Rendering video",verifying:"Preparing download"
};
type Job={id:string,key:string};
type Status={state:string,stage:string,frames:number,preview:string,download:string,audio:boolean,
  expires:number,remaining?:number,error?:{code:string,message:string}};
class Fault extends Error {
  constructor(public code:string,message:string,public delay=0){super(message)}
}
const key=()=>Array.from(crypto.getRandomValues(new Uint8Array(32)),n=>n.toString(16).padStart(2,"0")).join("");
async function request(path:string,token="",options:RequestInit={},ms=12000) {
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),ms);
  try {
    const response=await fetch(api+path,{...options,signal:controller.signal,cache:"no-store",
      headers:token?{Authorization:`Bearer ${token}`}:{}});
    if(!response.ok){
      const err=(await response.json().catch(()=>({}))).error;
      throw new Fault(err?.code||"service",err?.message||"Service unavailable. Please try again.",err?.retry);
    }
    return await response.json();
  } finally {clearTimeout(timer)}
}
function Rolling({value}:{value:number}){
  return <span className="rolling"><span key={value}>{value}</span></span>
}
function Clock({until}:{until:number}){
  const [now,tick]=useState(Date.now);
  useEffect(()=>{const id=setInterval(()=>tick(Date.now()),250);return ()=>clearInterval(id)},[]);
  const left=Math.max(0,Math.ceil((until-now)/1000));
  return <span role="timer"><Rolling value={Math.floor(left/60)}/> min <Rolling value={left%60}/> sec</span>
}

export default function Home(){
  const input=useRef<HTMLInputElement>(null),dialog=useRef<HTMLDialogElement>(null);
  const [info,setInfo]=useState("about");
  const [cfg,setCfg]=useState<{music:boolean,feedback:boolean,ttl:number,frames:number,maxBytes:number,fps:number,size:number[]}>();
  const [photo,setPhoto]=useState<File>();
  const [url,setUrl]=useState("");
  const [until,limit]=useState(0),[expiry,setExpiry]=useState(0);
  const [sent,setSent]=useState(0);
  const channel=useRef<BroadcastChannel|null>(null);
  useEffect(()=>{
    if(!photo){setUrl("");return}
    const u=URL.createObjectURL(photo);setUrl(u);
    return ()=>URL.revokeObjectURL(u)
  },[photo]);
  const [sound,setSound]=useState(false),[drag,setDrag]=useState(false);
  const [stage,setStage]=useState(""),[count,setCount]=useState(0);
  const [issue,setIssue]=useState(""),[notice,setNotice]=useState("");
  const [ready,setReady]=useState<Status>(),[saving,setSaving]=useState(false);
  const [retry,setRetry]=useState(false);
  const job=useRef<Job|null>(null), upload=useRef<File|null>(null);
  const epoch=useRef(0),timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  const busy=!!stage, active=busy||!!ready;
  const show=(text:string)=>{setInfo(text);dialog.current?.showModal()};
  const remember=(j:Job|null)=>{
    job.current=j;
    try{if(j?.id)sessionStorage.setItem("eyes",JSON.stringify(j));else sessionStorage.removeItem("eyes")}catch{}
  };
  async function reset(){
    const old=job.current;
    if(old?.id){
      try{await request("/api/jobs/"+old.id,old.key,{method:"DELETE"})}
      catch(e){if(!(e instanceof Fault && ["missing","expired"].includes(e.code))){
        setIssue("Could not confirm deletion. Please retry.");setNotice("Could not confirm deletion. Please retry.");return
      }}
    }
    setPhoto(undefined);setSent(0);
    epoch.current++;clearTimeout(timer.current);remember(null);upload.current=null;
    setReady(undefined);setStage("");setIssue("");setCount(0);setNotice("");setRetry(false);
  }
  function fail(err:unknown){
    const e=err instanceof Fault?err:new Fault("network","Connection lost. Check your network and retry.");
    if(e.code==="cooldown")limit(Date.now()+e.delay*1000);
    setIssue(e.code==="cooldown"?"":e.message);
    setStage("");setNotice("");setReady(undefined);
    if(["expired","missing","token","duplicate"].includes(e.code))remember(null);
    setRetry(e.code!=="cooldown"&&(!!job.current?.id||!!upload.current));
  }
  async function track(j:Job,n:number,attempt=0){
    if(n!==epoch.current)return;
    try {
      const s:Status=await request("/api/jobs/"+j.id,j.key);
      if(n!==epoch.current)return;
      setNotice("");
      if(s.state==="failed"){
        channel.current?.postMessage("sync");configure(false);
        remember(null);
        fail(new Fault(s.error!.code,s.error!.message));
        if(["format","size","decode","geometry","dimensions","multiple","clipped","no_pair"].includes(s.error!.code)){
          setRetry(false);upload.current=null;setPhoto(undefined);
        }
        if(s.error?.code==="soundtrack")setSound(false);
      }else if(s.state==="ready"){
        upload.current=null;setPhoto(undefined);setReady(s);setStage("");
        setExpiry(Date.now()+1000*(s.remaining??0));
        timer.current=setTimeout(()=>{if(n===epoch.current)fail(new Fault("expired","This creation has expired. Upload a photo to start again."))},
          s.remaining!==undefined?s.remaining*1000:Math.max(0,s.expires*1000-Date.now()));
      }else{
        setStage(s.stage);setCount(s.frames);
        timer.current=setTimeout(()=>track(j,n),s.stage==="rendering"?1000:1800);
      }
    }catch(e){
      if(n!==epoch.current)return;
      if(attempt<4&&(!(e instanceof Fault)||e.code==="service")){
        setNotice("Connection lost. Trying to reconnect…");
        timer.current=setTimeout(()=>track(j,n,attempt+1),2000*(attempt+1));
      }else fail(e);
    }
  }
  async function select(file:File){
    if(!cfg||busy)return;
    if(!["image/jpeg","image/webp","image/png"].includes(file.type))return setIssue("Choose a JPG, PNG or WebP photograph.");
    if(!file.size||file.size>cfg.maxBytes)return setIssue(`Choose a non-empty photo up to ${cfg.maxBytes/2**20} MiB.`);
    if(job.current?.id)return setIssue("Retry or dismiss the previous creation first.");
    await reset();setPhoto(file);upload.current=file;
  }
  function send(file:File,j:Job,n:number){
    return new Promise<{id:string}>((resolve,reject)=>{
      const xhr=new XMLHttpRequest();
      xhr.open("POST",api+"/api/jobs?audio="+sound);
      xhr.setRequestHeader("Authorization","Bearer "+j.key);
      xhr.responseType="json";xhr.timeout=45000;
      xhr.upload.onprogress=e=>{if(n===epoch.current&&e.lengthComputable)setSent(Math.floor(100*e.loaded/e.total))};
      xhr.onerror=xhr.ontimeout=()=>reject(new Error());
      xhr.onload=()=>{
        const e=xhr.response?.error;
        if(xhr.status===202&&xhr.response?.id)resolve(xhr.response);
        else reject(new Fault(e?.code||"service",e?.message||"Upload failed. Please retry.",e?.retry))
      };
      xhr.send(file)
    })
  }
  async function start(){
    if(busy||(!job.current?.id&&!upload.current))return;
    setSent(0);
    const n=++epoch.current;
    const j=job.current||{id:"",key:key()};
    remember(j);setStage(j.id?"checking":"uploading");setIssue("");setRetry(false);
    try{
      if(!j.id){
        const data=await send(upload.current!,j,n);
        if(n!==epoch.current){
          void request("/api/jobs/"+data.id,j.key,{method:"DELETE"}).catch(()=>{});
          return;
        }
        j.id=data.id;remember(j);
        channel.current?.postMessage("sync");configure(false);
      }
      await track(j,n);
    }catch(e){if(n===epoch.current)fail(e)}
  }
  function configure(initial=true){
    if(initial)setIssue("");
    request("/api/config").then(c=>{
      setCfg(c);if(initial||!c.music)setSound(c.music);
      limit(c.retry?Date.now()+c.retry*1000:0)
    }).catch(()=>{
      if(initial)setIssue("The studio is offline. Check your connection and reconnect.");
    });
  }
  useEffect(()=>{
    configure();
    const sync=()=>configure(false);
    window.addEventListener("focus",sync);
    if("BroadcastChannel" in window){
      channel.current=new BroadcastChannel("creation-limit");channel.current.onmessage=sync
    }
    try{
      const j=JSON.parse(sessionStorage.getItem("eyes")||"null");
      if(j?.id){remember(j);setStage("checking");void track(j,++epoch.current)}
    }catch{}
    return ()=>{epoch.current++;clearTimeout(timer.current);window.removeEventListener("focus",sync);channel.current?.close()};
  },[]);
  useEffect(()=>{
    if(!until)return;
    const t=setTimeout(()=>{limit(0);configure(false)},Math.max(0,until-Date.now()));
    const refresh=setInterval(()=>configure(false),15000);
    return ()=>{clearTimeout(t);clearInterval(refresh)}
  },[until]);
  async function download(){
    const j=job.current!;
    setSaving(true);setNotice("");
    try{
      const s=await request("/api/jobs/"+j.id,j.key);
      const r=await fetch(api+s.download,{signal:AbortSignal.timeout(60000)});
      if(!r.ok)throw Error();
      const blob=await r.blob();
      if(!blob.size||blob.type!=="video/mp4")throw Error();
      const link=document.createElement("a");
      link.href=URL.createObjectURL(blob);link.download="ascii-eyes.mp4";
      document.body.append(link);link.click();link.remove();
      setTimeout(()=>URL.revokeObjectURL(link.href),60000);
    }catch{setNotice("Your video is ready. Try downloading it again.")}
    finally{setSaving(false)}
  }
  const ttl=cfg?`${Math.ceil(cfg.ttl/60)} minutes`:"a short time";
  return <>
    {!active&&<main className="studio">
      <section className="intro">
        <h1><span>A photograph,</span><br/><em>seen differently.</em></h1>
        <p>Turn a portrait into a moving canvas of characters.</p>
      </section>
      <figure className="hero">
        <Portrait/>
      </figure>
      <section className="tool">
        <input ref={input} hidden type="file" aria-label="Photograph" accept="image/jpeg,image/png,image/webp"
          onChange={e=>{const file=e.target.files?.[0];e.target.value="";if(file)void select(file)}}/>
        <div className={"drop "+(drag?"drag":"")} onDragOver={e=>{e.preventDefault();setDrag(true)}}
          onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);
            if(cfg&&e.dataTransfer.files.length===1)void select(e.dataTransfer.files[0]);else setIssue("Choose one photograph at a time.")}}>
          {photo?<div className="selected">
            {url&&<img src={url} alt="Selected photograph" onError={()=>setIssue("Couldn’t read the preview. Check the file or replace it.")}/>}
            <button onClick={()=>input.current?.click()}>Replace</button><button onClick={reset}>Remove</button>
          </div>:<button className="pick" disabled={!cfg} onClick={()=>input.current?.click()}>
            <Upload/><strong>Upload a photograph</strong><span>or drag and drop here</span>
            <small>JPG, PNG, WebP {cfg&&` · up to ${cfg.maxBytes/2**20} MiB`}</small></button>}
        <div className="sound flex items-center gap-3">
          <Music size={22}/>
          <button className="grow text-left" aria-label="Soundtrack details" onClick={()=>show("credits")}>
            {!cfg?"Checking soundtrack…":!cfg.music?"Silent export":(process.env.NEXT_PUBLIC_TRACK||"Ruposh · Wajhi Farooki")+(!sound?" · Off":"")}
          </button>
          <button className="switch" role="switch" aria-checked={sound} aria-label="Include soundtrack" disabled={!cfg?.music}
            onClick={()=>{setSound(!sound);if(!job.current?.id)remember(null)}}><span/></button>
        </div>
        </div>
        {!!until&&!job.current?.id&&<p className="limit">This network has used all three creations in 15 minutes. Try again in <Clock until={until}/>.</p>}
        {issue&&<div role="alert">{issue} {!cfg?<button onClick={()=>configure()}>Reconnect</button>:retry&&<button disabled={!!until&&!job.current?.id} onClick={start}>Retry</button>}
          {job.current?.id&&<button onClick={reset}>Dismiss and delete</button>}</div>}
        {photo&&!retry&&<button className="primary" disabled={!cfg||!!until} onClick={start}>Create Video <ArrowRight size={19}/></button>}
      </section>
    </main>}
    {busy&&<main className="wait">
      <Eye/>
      <h1>Creating your <em>video…</em></h1>
      {stage==="rendering"&&cfg&&count<cfg.frames&&<progress aria-label="Frames rendered" value={count} max={cfg.frames}/>}
      <div role="status">{notice||labels[stage]||"Preparing your portrait"} {stage==="rendering"&&cfg&&!notice&&<><Rolling value={count}/> / {cfg.frames} frames</>}
      {stage==="uploading"&&sent>0&&` · ${sent}% sent`}</div>
      <button onClick={reset}>Cancel</button>
    </main>}
    {ready&&<main className="result">
      <h1>Your video is <em>ready.</em></h1>
      <video controls playsInline preload="auto" src={api+ready.preview}
        onError={()=>setNotice("Preview unavailable. You can still download your video.")}/>
      {notice&&<div role="alert">{notice} <button onClick={()=>{clearTimeout(timer.current);void track(job.current!,epoch.current)}}>Refresh preview</button></div>}
      <button className="primary" disabled={saving} onClick={download}><ArrowDownToLine size={18}/>{saving?"Saving…":"Download Video"}</button>
      <button className="secondary" onClick={reset} disabled={saving}>Create Another</button>
      <p>{cfg&&`${cfg.size.join(" × ")} · ${cfg.fps} FPS · ${cfg.frames/cfg.fps} sec · MP4 · `}{ready.audio?"With soundtrack":"Silent"}</p>
      <small>Expires in <Clock until={expiry}/>. Creating another deletes this video.</small>
    </main>}
    <footer>
      <button onClick={()=>show("privacy")}><LockKeyhole/>Private processing</button>
      <span><Zap/>No account required</span>
      <button onClick={()=>show("privacy")}><Trash2/>Automatic deletion</button>
      {cfg?.feedback&&<Feedback/>}
    </footer>
    <dialog ref={dialog} aria-labelledby="detail-title">
      <button className="close" onClick={()=>dialog.current?.close()} aria-label="Close"><X/></button>
      <h2 id="detail-title">{info==="privacy"?"Your privacy":"Soundtrack"}</h2>
      {info==="privacy"?<p>Only upload photos you have permission to use. The server removes your photo after decoding or queue expiry. Your video expires {ttl} after creation. Cleanup runs while the service is online. We don’t identify people, train on photos or publish your work.</p>:
      <p>{cfg?.music?"Turn sound off for a silent video.":"This studio exports silent videos."} {process.env.NEXT_PUBLIC_CREDITS}</p>}
    </dialog>
  </>
}
