import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { Archivo, Big_Shoulders_Display, IBM_Plex_Mono, Instrument_Serif } from 'next/font/google';
import './globals.css';

const display = Big_Shoulders_Display({
  subsets: ['latin'],
  weight: ['400', '700', '900'],
  variable: '--f-display',
});
const body = Archivo({
  subsets: ['latin'],
  axes: ['wdth'],
  variable: '--f-body',
});
const mono = IBM_Plex_Mono({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  variable: '--f-mono',
});
const serif = Instrument_Serif({
  subsets: ['latin'],
  weight: '400',
  style: ['italic', 'normal'],
  variable: '--f-serif',
});

export const metadata: Metadata = {
  title: 'CodeVouch — Chain of Custody',
  description:
    'Evidence-chained COBOL to Java modernization: every line traced, every change reviewed by a human.',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable} ${serif.variable}`}>
      <body>{children}</body>
    </html>
  );
}
