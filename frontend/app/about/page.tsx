import {pageMeta} from "../meta";
export const metadata=pageMeta("/about/","About ASCII EYES","Why I built ASCII EYES and how ordinary characters become a moving portrait.");
const creator=process.env.NEXT_PUBLIC_CREATOR || "I wanted to see what would happen if I drew a photograph using only the characters on a keyboard. I started with the eyes. Even a tiny change in where someone looks can change the whole expression.";
import {repository as repo} from "../repository";
export default function About(){
  return <main className="reading">
    <img src="/study.webp" className="illustration" alt="An eye drawn in characters beneath a burgundy sun"/>
    <h1>About <em>ASCII EYES</em></h1>
    <p className="lead">ASCII EYES turns one photograph into a short film drawn with type.</p>
    <section><h2>Why I made it</h2><p>{creator}</p></section>
    <section><h2>How it works</h2><p>When you upload a photo, the app finds both eyes and crops the area around them. It follows the curves of the lids and the light in the eyes, then redraws the portrait frame by frame.</p></section>
    <section><h2>Why ASCII?</h2><p>A full stop leaves most of its space empty. An @ fills almost all of it. Put enough letters, punctuation marks and symbols together and you can draw the shadow under a brow or the reflection in an eye.</p></section>
    <section><h2>What moves?</h2><p>I could have laid a pattern of letters over the photo. Instead, the letters themselves make the picture. The program measures how much space each mark fills and which way its strokes run. As the view shifts or an eyelid moves, it chooses the marks again. The same photo carries all five shots.</p></section>
    <section id="source"><h2>Run it yourself</h2>
      <p>{repo?<a href={repo} target="_blank" rel="noopener noreferrer">View ASCII EYES on GitHub.</a>:"The source release is being prepared."} The README explains how to run the studio on your own computer.</p>
      <p>You can make as many portraits as you like locally. On the hosted version, people sharing an IP address share three creations in any 15 minutes.</p>
    </section><a href="/" className="primary">Create a portrait</a>
  </main>
}
