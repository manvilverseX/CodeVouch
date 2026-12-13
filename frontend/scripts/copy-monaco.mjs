// Serves the Monaco editor from this app instead of a public CDN, so the demo works offline.
import { cpSync, rmSync } from 'node:fs';

rmSync('public/monaco', { recursive: true, force: true });
cpSync('node_modules/monaco-editor/min/vs', 'public/monaco/vs', { recursive: true });
