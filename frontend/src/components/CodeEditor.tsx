'use client';

import dynamic from 'next/dynamic';
import type { OnChange, OnMount } from '@monaco-editor/react';

const MonacoEditor = dynamic(() => import('@monaco-editor/react'), {
  ssr: false,
  loading: () => (
    <div className="flex h-[420px] w-full items-center justify-center rounded-lg border border-slate-800 bg-slate-950 text-sm text-slate-400">
      Loading code editor...
    </div>
  ),
});

export interface CodeEditorProps {
  value: string;
  language?: string;
  height?: string;
  readOnly?: boolean;
  theme?: 'vs-dark' | 'light';
  onChange?: OnChange;
  onMount?: OnMount;
}

/**
 * SSR-safe wrapper around `@monaco-editor/react` loaded dynamically on the client.
 */
export function CodeEditor({
  value,
  language = 'plaintext',
  height = '420px',
  readOnly = false,
  theme = 'vs-dark',
  onChange,
  onMount,
}: CodeEditorProps) {
  return (
    <div className="overflow-hidden rounded-lg border border-slate-800 bg-slate-950">
      <MonacoEditor
        height={height}
        language={language}
        value={value}
        theme={theme}
        onChange={onChange}
        onMount={onMount}
        options={{
          readOnly,
          minimap: { enabled: false },
          fontSize: 13,
          lineNumbers: 'on',
          scrollBeyondLastLine: false,
          automaticLayout: true,
          tabSize: 2,
        }}
      />
    </div>
  );
}

export default CodeEditor;
