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
      <body className="min-h-screen bg-[#4A0D14] font-sans text-[#F5DABF] antialiased selection:bg-[#F5DABF] selection:text-[#4A0D14]">
        {children}
      </body>
    </html>
  );
}
