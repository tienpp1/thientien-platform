import type { Metadata } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { version } from "../../package.json";
import "./globals.css";

export const metadata: Metadata = {
  title: "Phần mềm quản lý Thiên Tiến",
};

export default async function RootLayout({
  children,
}: {
  children: ReactNode;
}) {
  await connection();
  const isDemo = (process.env.APP_MODE || "demo") === "demo";

  return (
    <html lang="vi">
      <body className="flex min-h-dvh flex-col">
        {isDemo && (
          <div className="border-b border-amber-200 bg-amber-100 px-4 py-2 text-center text-sm font-semibold text-amber-950">
            DỮ LIỆU GIẢ LẬP — chỉ để thử chức năng
          </div>
        )}
        {children}
        <footer className="px-4 py-5 text-center text-xs text-muted-foreground">
          Phiên bản {version}
        </footer>
      </body>
    </html>
  );
}
