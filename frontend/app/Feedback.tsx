"use client";
import {useRef,useState} from "react";
import {X} from "lucide-react";

export default function Feedback(){
  const dialog=useRef<HTMLDialogElement>(null);
  const [sending,setSending]=useState(false),[error,setError]=useState(""),[sent,setSent]=useState(false);
  async function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault();
    if(sending)return;
    const body=Object.fromEntries(new FormData(e.currentTarget));
    if(!String(body.message).trim())return setError("Write a message before sending.");
    setSending(true);setError("");
    try{
      const response=await fetch((process.env.NEXT_PUBLIC_API||"")+"/api/feedback",{
        method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),
        signal:AbortSignal.timeout(30000)
      });
      const data=await response.json();
      if(response.ok&&data.sent)setSent(true);
      else setError(response.status===429?`Please try again in ${Math.ceil(data.error.retry/60)} min.`:
        data.error?.message||"Please try again later.")
    }catch{setError("I couldn’t confirm delivery. Check your connection and try again.")}
    finally{setSending(false)}
  }
  return <>
    <button className="contact" onClick={()=>{setSent(false);setError("");dialog.current?.showModal()}}>I’d love to hear from you.</button>
    <dialog className="feedback" ref={dialog} aria-labelledby="feedback-title">
      <button className="close" aria-label="Close" onClick={()=>dialog.current?.close()}><X/></button>
      <h2 id="feedback-title">Send a note</h2>
      {sent?<p role="status">Thanks for writing. Your message was sent.</p>:
      <form onSubmit={submit}>
        <label>What’s on your mind?
          <select name="category">{["Feedback / suggestion","Bug report","Appreciation","Collaboration / other"].map(c=><option key={c}>{c}</option>)}</select>
        </label>
        <label>Message<textarea name="message" rows={5} required maxLength={3000}/></label>
        <label>Email (optional)<input type="email" name="email" autoComplete="email" maxLength={254}/></label>
        <input hidden tabIndex={-1} aria-hidden="true" autoComplete="off" name="website"/>
        <small>This goes straight to my inbox. Include an email if you’d like a reply.</small>
        {error&&<p role="alert">{error}</p>}
        <button className="primary" disabled={sending}>{sending?"Sending…":"Send message"}</button>
      </form>}
    </dialog>
  </>
}
