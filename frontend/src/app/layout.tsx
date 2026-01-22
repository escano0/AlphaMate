import type { Metadata } from "next";
import "./globals.css";
import { Header } from "@/components/ui/Header";

export const metadata: Metadata = {
  title: "AlphaMate - AI Trading Assistant",
  description: "AI Trading Assistant for China A-shares",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body className="antialiased bg-gray-50 dark:bg-gray-900 min-h-screen">
        <div className="flex flex-col min-h-screen">
          {/* Header with Auth UI */}
          <Header />

          {/* Main Content */}
          <main className="flex-1">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
              {children}
            </div>
          </main>

          {/* Footer */}
          <footer className="bg-white dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
              <p className="text-center text-sm text-gray-500 dark:text-gray-400">
                AlphaMate v0.1.0 - Phase 1 Simulator
              </p>
            </div>
          </footer>
        </div>
      </body>
    </html>
  );
}
