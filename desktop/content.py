"""Extract literal editorial content at build time. No JS runtime in the app."""
import json
import re


def website(root):
    app=root/"frontend/app"
    guide=(app/"guide/page.tsx").read_text(encoding="utf8")
    about=(app/"about/page.tsx").read_text(encoding="utf8")
    examples=json.loads(guide.split("const examples=",1)[1].split(";",1)[0])
    story=re.findall(r"<section><h2>(.*?)</h2><p>(.*?)</p>",about)
    if len(examples)!=5 or len(story)!=4:
        raise ValueError("Review the updated website copy before packaging")
    story[0]=(story[0][0],about.split('|| "',1)[1].split('";',1)[0])
    return dict(examples=examples,story=story,prompt=guide.split("const prompt=`")[1].split("`")[0],
                intro=guide.split('className="lead">')[1].split("</p>")[0],
                advice=guide.split("light?</h2>")[1].split("<p>")[1].split("</p>")[0])
