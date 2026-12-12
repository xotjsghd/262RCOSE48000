import type { Metadata } from "next";
import { Geist, Geist_Mono, Jua } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

// Rounded Korean display font for titles, buttons and names (body text keeps the plain font).
const jua = Jua({
  variable: "--font-jua",
  weight: "400",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "MathToon",
  description: "분수의 덧셈과 뺄셈 수학 만화 모험",
};

// Runs before the first paint: marks an admin session so the session-check screen is drawn
// dark from the start (the app itself only knows the role after its JavaScript loads).
const roleScript =
  'try{if(sessionStorage.getItem("mathtoon_access_token")&&' +
  'sessionStorage.getItem("mathtoon_role")==="admin")' +
  'document.documentElement.dataset.role="admin"}catch(e){}';

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="ko"
      className={`${geistSans.variable} ${geistMono.variable} ${jua.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: roleScript }} />
      </head>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
