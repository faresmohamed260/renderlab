import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {title:"RenderLab Playground",description:"Local inference development playground"};
export default function RootLayout({children}:{children:React.ReactNode}) {
  return <html lang="en" data-theme="dark"><body>{children}</body></html>;
}
