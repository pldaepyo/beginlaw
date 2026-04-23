import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "BeginLaw",
  description: "한국 법률 리서치 · 소장 작성 서비스"
};

export default function RootLayout({
  children
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ko">
      <body style={{ fontFamily: "system-ui, sans-serif", margin: 0 }}>
        {children}
      </body>
    </html>
  );
}
