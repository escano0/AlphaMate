import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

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
          {/* Header */}
          <header className="bg-white dark:bg-gray-800 shadow-sm border-b border-gray-200 dark:border-gray-700">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
              <div className="flex justify-between h-16 items-center">
                <div className="flex items-center space-x-8">
                  <Link href="/" className="flex items-center">
                    <h1 className="text-xl font-bold text-primary-600">AlphaMate</h1>
                    <span className="ml-2 text-sm text-gray-500 dark:text-gray-400">
                      AI Trading Assistant
                    </span>
                  </Link>
                  {/* Navigation */}
                  <nav className="hidden md:flex items-center space-x-6">
                    <Link
                      href="/"
                      className="text-sm font-medium text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400"
                    >
                      Dashboard
                    </Link>
                    <Link
                      href="/trades"
                      className="text-sm font-medium text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400"
                    >
                      交易记录
                    </Link>
                    <Link
                      href="/decisions"
                      className="text-sm font-medium text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400"
                    >
                      AI决策
                    </Link>
                  </nav>
                </div>
                <div className="flex items-center space-x-4">
                  <span className="text-sm text-gray-600 dark:text-gray-300">
                    A股模拟盘
                  </span>
                  <div className="px-3 py-1 text-xs font-medium bg-green-100 text-green-800 rounded-full">
                    在线
                  </div>
                </div>
              </div>
            </div>
          </header>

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
                AlphaMate v0.1.0 - Phase 1 模拟盘
              </p>
            </div>
          </footer>
        </div>
      </body>
    </html>
  );
}
