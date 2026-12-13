import type { Metadata } from 'next';
import type { ReactNode } from 'react';
// Bundled font files, so neither the build nor the page depends on a font service.
import '@fontsource/big-shoulders-display/latin-400';
import '@fontsource/big-shoulders-display/latin-700';
import '@fontsource/big-shoulders-display/latin-900';
import '@fontsource-variable/archivo/wdth';
import '@fontsource/ibm-plex-mono/latin-400';
import '@fontsource/ibm-plex-mono/latin-500';
import '@fontsource/ibm-plex-mono/latin-600';
import '@fontsource/instrument-serif/latin-400';
import '@fontsource/instrument-serif/latin-400-italic';
import './globals.css';
import './extras.css';

export const metadata: Metadata = {
  title: 'CodeVouch — Chain of Custody',
  description:
    'Evidence-chained COBOL to Java modernization: every line traced, every change reviewed by a human.',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
