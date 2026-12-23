import type {Metadata} from "next";

const site=new URL(process.env.NEXT_PUBLIC_SITE_URL||"http://127.0.0.1:8000");
export function pageMeta(path:string,title:string,description:string):Metadata{
  const url=new URL(path,site).href;
  const image={url:new URL("/portrait-v1.jpg",site).href,width:1200,height:630,
    alt:"ASCII EYES — a pair of eyes drawn from keyboard characters"};
  return {metadataBase:site,title,description,alternates:{canonical:url},icons:{icon:"/favicon.ico"},
    openGraph:{type:"website",siteName:"ASCII EYES",title,description,url,images:[image]},
    twitter:{card:"summary_large_image",title,description,images:[image]}};
}
