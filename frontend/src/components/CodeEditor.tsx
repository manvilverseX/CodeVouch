'use client';

import dynamic from 'next/dynamic';
import { useEffect, useRef } from 'react';
import type { OnMount } from '@monaco-editor/react';

// Client-only (ssr: false), and loaded from this app (scripts/copy-monaco.mjs), not from a CDN.
const Monaco = dynamic(
  () =>
    import('@monaco-editor/react').then((m) => {
      m.loader.config({ paths: { vs: '/monaco/vs' } });
      return m;
    }),
  {
    ssr: false,
    loading: () => <div className="t-tag" style={{ padding: 20 }}>Loading editor…</div>,
  },
);

type MountedEditor = Parameters<OnMount>[0];
type MountedMonaco = Parameters<OnMount>[1];

export interface CodeEditorProps {
  value: string;
  language?: string;
  readOnly?: boolean;
  highlight?: { start: number; end: number; tone: 'info' | 'error' } | null;
  onChange?: (value: string) => void;
}

/** Monaco in the design's colours, filling its parent, with whole-line file:line highlights. */
export default function CodeEditor({ value, language = 'plaintext', readOnly = false, highlight = null, onChange }: CodeEditorProps) {
  const editorRef = useRef<MountedEditor | null>(null);
  const monacoRef = useRef<MountedMonaco | null>(null);
  const decorations = useRef<ReturnType<MountedEditor['createDecorationsCollection']> | null>(null);

  const apply = () => {
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    if (!editor || !monaco) return;
    decorations.current ??= editor.createDecorationsCollection();
    if (!highlight) {
      decorations.current.clear();
      return;
    }
    const last = editor.getModel()?.getLineCount() ?? 1;
    const start = Math.max(1, Math.min(highlight.start, last));
    const end = Math.max(start, Math.min(highlight.end, last));
    decorations.current.set([
      {
        range: new monaco.Range(start, 1, end, 1),
        options: {
          isWholeLine: true,
          className: `mon-line-${highlight.tone}`,
          linesDecorationsClassName: `mon-gutter-${highlight.tone}`,
          overviewRuler: {
            color: highlight.tone === 'error' ? '#ff8a2a' : '#8cffa8',
            position: monaco.editor.OverviewRulerLane.Full,
          },
        },
      },
    ]);
    editor.revealLineInCenter(start);
  };

  useEffect(apply, [value, highlight]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Monaco
      height="100%"
      language={language}
      value={value}
      onChange={(v) => onChange?.(v ?? '')}
      theme="custody"
      beforeMount={(m) => {
        m.editor.defineTheme('custody', {
          base: 'vs-dark',
          inherit: true,
          rules: [
            { token: 'keyword', foreground: '6f8bff' },
            { token: 'comment', foreground: '6f7a70', fontStyle: 'italic' },
            { token: 'number', foreground: '8cffa8' },
          ],
          colors: { 'editor.background': '#07080a', 'editorLineNumber.foreground': '#4b5058' },
        });
      }}
      onMount={(editor, monaco) => {
        editorRef.current = editor;
        monacoRef.current = monaco;
        apply();
      }}
      options={{
        readOnly,
        fontFamily: 'IBM Plex Mono, monospace',
        fontSize: 13,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        automaticLayout: true,
        padding: { top: 14 },
      }}
    />
  );
}
