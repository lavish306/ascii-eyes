"use client";
import {useRef,useState} from "react";
import {Check,Copy,X} from "lucide-react";

const prompt=`Use the supplied photograph as the identity reference. Preserve this person’s facial structure, proportions, age, skin tone, expression and eye shape. Keep natural skin texture. Improve lighting, clarity and sharpness gently. Use a well-lit frontal or slightly angled portrait with both eyes clearly visible wherever possible. Leave room around the forehead, eyebrows, bridge of the nose and upper cheeks. Avoid beautification, smoothing, excessive filters, artificial eyes or changing facial features. If details are hidden, ask for a clearer reference instead of inventing them. Return a high-resolution, realistic portrait suitable for ASCII EYES.`;
const examples=[
  ["Clear front-facing portrait","Both eyes are visible, sharp and evenly lit."],
  ["Sharp eye close-up","A close crop works when both eyes and surrounding details remain clear."],
  ["Too much side angle","Avoid angles where one eye becomes difficult to see."],
  ["Heavy shadows","Strong shadows can hide important eye details."],
  ["Out of focus","Blur makes it difficult to detect the eye edges accurately."]
];
export default function Guide(){
  const [status,set]=useState("");
  const text=useRef<HTMLParagraphElement>(null);
  async function copy(){
    try{await navigator.clipboard.writeText(prompt);set("Prompt copied.")}
    catch{window.getSelection()?.selectAllChildren(text.current!);set("Text selected. Use your device’s Copy command.")}
  }
  return <main className="guide">
    <h1>Photo <em>Guide</em></h1>
    <p className="lead">Use a clear front-facing portrait or a detailed close-up of both eyes. Keep the camera level and the light even.</p>
    <div className="examples">{examples.map(([title,caption],i)=><figure key={title}>
      <div className="example-photo">
        <img src={`/guide-${i}.jpg`} width="1122" height="1402" alt={title}/>
        <span className={i<2?"good":"avoid"} aria-hidden="true">{i<2?<Check/>:<X/>}</span>
      </div>
      <figcaption><small>{i<2?"Good":"Not ideal"}</small><strong>{title}</strong>{caption}</figcaption>
    </figure>)}</div>
    <section><h2>Need a little more light?</h2>
    <p>Try this prompt in an image editor you trust. Copying it sends no photo anywhere. Check the editor’s privacy terms before sharing a portrait.</p>
    <p ref={text} className="prompt">{prompt}</p>
    <button className="primary" onClick={copy}><Copy size={18}/>Copy prompt</button> <span role="status">{status}</span>
    </section><a href="/">Back to Create</a>
  </main>
}
