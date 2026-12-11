'use client';

import { useEffect, useRef } from 'react';
import dynamic from 'next/dynamic';
import type { OnChange, OnMount } from '@monaco-editor/react';

const MonacoEditor = dynamic(() => import('@monaco-editor/react'), {
  ssr: false,
  loading: () => (
    <div className="flex h-[420px] w-full items-center justify-center rounded-xl border border-[#F5DABF]/20 bg-slate-950 text-sm text-slate-300">
      Loading code editor...
    </div>
  ),
});

export interface CodeHighlightRange {
  startLine: number;
  endLine?: number;
}

export type CodeHighlightTone = 'info' | 'risk' | 'error';

export interface CodeEditorProps {
  value: string;
  language?: string;
  height?: string;
  readOnly?: boolean;
  theme?: 'vs-dark' | 'light';
  highlightedRange?: CodeHighlightRange | null;
  highlightTone?: CodeHighlightTone;
  onChange?: OnChange;
  onMount?: OnMount;
}

type MountedEditor = Parameters<OnMount>[0];
type MountedMonaco = Parameters<OnMount>[1];
type EditorDecorationsCollection = ReturnType<MountedEditor['createDecorationsCollection']>;

const HIGHLIGHT_CLASSES: Record<
  CodeHighlightTone,
  { lineClass: string; gutterClass: string; overviewColor: string }
> = {
  info: {
    lineClass: 'cv-monaco-line-info',
    gutterClass: 'cv-monaco-gutter-info',
    overviewColor: '#38bdf8',
  },
  risk: {
    lineClass: 'cv-monaco-line-risk',
    gutterClass: 'cv-monaco-gutter-risk',
    overviewColor: '#fbbf24',
  },
  error: {
    lineClass: 'cv-monaco-line-error',
    gutterClass: 'cv-monaco-gutter-error',
    overviewColor: '#fb7185',
  },
};

/**
 * SSR-safe wrapper around `@monaco-editor/react` loaded dynamically on the client
 * with an intentional dark contrast editor surface inside the burgundy workspace.
 */
export function CodeEditor({
  value,
  language = 'plaintext',
  height = '420px',
  readOnly = false,
  theme = 'vs-dark',
  highlightedRange = null,
  highlightTone = 'info',
  onChange,
  onMount,
}: CodeEditorProps) {
  const editorRef = useRef<MountedEditor | null>(null);
  const monacoRef = useRef<MountedMonaco | null>(null);
  const decorationsRef = useRef<EditorDecorationsCollection | null>(null);

  const applyHighlight = (
    editor: MountedEditor | null,
    monaco: MountedMonaco | null,
    range: CodeHighlightRange | null,
    tone: CodeHighlightTone,
  ) => {
    if (!editor || !monaco) {
      return;
    }

    if (!decorationsRef.current) {
      decorationsRef.current = editor.createDecorationsCollection();
    }

    if (!range) {
      decorationsRef.current.clear();
      return;
    }

    const model = editor.getModel();
    const maxLines = model ? model.getLineCount() : 1;
    const startLine = Math.max(1, Math.min(range.startLine, maxLines));
    const endLine = Math.max(startLine, Math.min(range.endLine ?? startLine, maxLines));
    const toneStyle = HIGHLIGHT_CLASSES[tone];

    decorationsRef.current.set([
      {
        range: new monaco.Range(startLine, 1, endLine, 1),
        options: {
          isWholeLine: true,
          className: toneStyle.lineClass,
          linesDecorationsClassName: toneStyle.gutterClass,
          overviewRuler: {
            color: toneStyle.overviewColor,
            position: monaco.editor.OverviewRulerLane.Full,
          },
        },
      },
    ]);

    editor.revealLineInCenter(startLine);
    editor.setPosition({ lineNumber: startLine, column: 1 });
  };

  useEffect(() => {
    applyHighlight(editorRef.current, monacoRef.current, highlightedRange, highlightTone);
  }, [value, highlightedRange, highlightTone]);

  const handleMount: OnMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;
    applyHighlight(editor, monaco, highlightedRange, highlightTone);
    onMount?.(editor, monaco);
  };

  return (
    <div className="overflow-hidden rounded-xl border border-[#F5DABF]/20 bg-slate-950 shadow-sm">
      <MonacoEditor
        height={height}
        language={language}
        value={value}
        theme={theme}
        onChange={onChange}
        onMount={handleMount}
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
