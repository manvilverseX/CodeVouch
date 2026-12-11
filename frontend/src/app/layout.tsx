import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import './globals.css';

export const metadata: Metadata = {
  title: 'CodeVouch — Legacy COBOL Verification & Modernization Platform',
  description:
    'Evidence-driven legacy COBOL understanding, observed behavioural parity verification, and per-change human review.',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#4B0E16] font-sans text-[#FFF9F2] antialiased selection:bg-[#F5E1C8] selection:text-[#4A0D15]">
        {children}
      </body>
    </html>
  );
}
