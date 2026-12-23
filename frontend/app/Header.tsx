"use client";
import {usePathname} from "next/navigation";
import {useRef,useState} from "react";
import {Menu,X} from "lucide-react";
import {repository as repo} from "./repository";

export default function Header(){
  const path=usePathname().replace(/\/$/,"");
  const [open,toggle]=useState(false);
  const trigger=useRef<HTMLButtonElement>(null);
  return <header onKeyDown={e=>{if(e.key==="Escape"){toggle(false);trigger.current?.focus()}}}>
    <a className="brand" href="/"><img alt="" src="/mark.webp" width="62"/>ASCII EYES</a>
    <span className="motto">A different way to see.</span>
    <button className="menu" ref={trigger} aria-controls="links" aria-expanded={open} aria-label="Menu" onClick={()=>toggle(!open)}>{open?<X/>:<Menu/>}</button>
    <nav id="links" className={open?"open":""}>
      {Object.entries({"":"Create","/about":"About","/guide":"Photo Guide"}).map(([url,title])=>
        <a key={url} aria-current={path===url?"page":undefined} href={url+"/"}>{title}</a>)}
      <a href={repo||"/about/#source"} aria-label={repo?"View ASCII EYES on GitHub":"GitHub and source availability"}
         target={repo?"_blank":undefined} rel={repo?"noopener noreferrer":undefined} className="repo">
        <svg viewBox="0 0 24 24" width="29" fill="currentColor" aria-hidden="true"><path d="M12 .5a12 12 0 00-3.8 23.4c.6.1.8-.3.8-.6v-2.2c-3.4.7-4.1-1.4-4.1-1.4-.5-1.4-1.3-1.8-1.3-1.8-1.1-.7.1-.7.1-.7 1.2.1 1.9 1.3 1.9 1.3 1.1 1.9 2.8 1.4 3.5 1.1.1-.8.4-1.4.8-1.7-2.7-.3-5.5-1.3-5.5-6A4.7 4.7 0 015.7 9c-.2-.4-.6-1.7.1-3.4 0 0 1-.3 3.3 1.2a11.5 11.5 0 016 0c2.3-1.5 3.3-1.2 3.3-1.2.7 1.7.3 3 .1 3.4a4.7 4.7 0 011.3 3.2c0 4.6-2.8 5.6-5.5 5.9.5.4.9 1.1.9 2.3v3c0 .3.2.7.8.6A12 12 0 0012 .5Z"/></svg>
      </a>
    </nav>
  </header>
}
