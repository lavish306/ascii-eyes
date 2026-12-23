import "@fontsource/instrument-serif/latin-400.css";
import "@fontsource/instrument-serif/latin-400-italic.css";
import "@fontsource-variable/manrope";
import "./style.css";
import Header from "./Header";

import {pageMeta} from "./meta";
export const viewport={themeColor:"#741421"};
export const metadata=pageMeta("/","ASCII EYES — Moving portraits","Turn one photograph into a 15-second moving portrait drawn with ASCII characters.");

export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="en"><body><div className="shell"><Header/>{children}</div></body></html>;
}
