/** Project and team facts shown in the About view and the Overview footer. */
export const PROJECT_INFO = {
  name: 'CodeVouch',
  summary:
    'CodeVouch builds an evidence chain for verifying AI-assisted COBOL-to-Java modernization against executable legacy behavior.',
  challenge: "CODERED '26 — Track 1, Problem Statement 01",
  challengeProvider: "Niveus Solutions (NTT DATA's Google Cloud Business Unit)",
  category: 'Verified AI Modernization of Legacy Code',
  primaryUser: 'Enterprise Modernization Engineer',
  repositoryUrl: 'https://github.com/manvilverseX/CodeVouch',
  repositoryLabel: 'manvilverseX/CodeVouch',
  team: {
    name: 'Eternals',
    members: ['Manvil', 'Suhas', 'Swarna', 'Bhuvan'],
  },
} as const;

export const WORKFLOW_STAGES = [
  {
    step: 1,
    title: 'Understand',
    description:
      'Extract business rules from executable COBOL statements and link them to exact source lines.',
  },
  {
    step: 2,
    title: 'Validate',
    description:
      'Generate characterization tests, compare expected behavior against the unmodified COBOL oracle, and capture evidence.',
  },
  {
    step: 3,
    title: 'Translate & Compare',
    description:
      'Generate Java, compare its behavior against COBOL, apply bounded repair, and record parity evidence.',
  },
] as const;
