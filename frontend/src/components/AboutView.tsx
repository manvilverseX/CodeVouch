import { ArrowUpRight } from 'lucide-react';
import { FeatureStatusBadge, StatusBadge } from '@/components/FeatureStatusBadge';
import GitHubMark from '@/components/GitHubMark';
import {
  FEATURE_STATUS,
  FEATURE_STATUS_MEANING,
  FEATURE_STATUS_ORDER,
  type FeatureId,
} from '@/data/feature-status';
import { PROJECT_INFO, WORKFLOW_STAGES } from '@/data/project-info';

const PROJECT_FACTS: Array<[label: string, value: string]> = [
  ['Challenge', PROJECT_INFO.challenge],
  ['Challenge provider', PROJECT_INFO.challengeProvider],
  ['Project category', PROJECT_INFO.category],
  ['Primary user', PROJECT_INFO.primaryUser],
];

const PRINCIPLES: Array<{ text: string; feature: FeatureId }> = [
  { text: 'Exact 1-based COBOL source-line traceability', feature: 'sourceNavigation' },
  { text: 'Human review of each individual change unit', feature: 'humanReview' },
  { text: 'B0, B1, and B2 benchmark comparison', feature: 'recordedBenchmark' },
  {
    text: 'Reporting of run time, token usage, and list-price-equivalent cost',
    feature: 'recordedBenchmark',
  },
  { text: 'Audit events linked through a SHA-256 hash chain', feature: 'auditChain' },
];

const FEATURE_IDS = Object.keys(FEATURE_STATUS) as FeatureId[];

/** View 5 — who built CodeVouch, what it is for, and how finished each part is. */
export function AboutView() {
  return (
    <div className="cv-view-enter flex flex-col gap-12">
      <header className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-end">
        <div>
          <p className="text-sm text-ash">About {PROJECT_INFO.name}</p>
          <h1 className="mt-2 max-w-3xl font-display text-4xl font-bold leading-[1.05] text-bone sm:text-5xl">
            {PROJECT_INFO.category}
          </h1>
          <p className="mt-5 max-w-2xl cv-note text-sand">
            {PROJECT_INFO.summary}
          </p>
        </div>

        <a
          href={PROJECT_INFO.repositoryUrl}
          target="_blank"
          rel="noreferrer"
          className="cv-corners group relative flex items-center gap-4 border border-bone/20 bg-panel p-5 transition-colors hover:border-phosphor/60 hover:bg-raised"
        >
          <GitHubMark className="h-11 w-11 shrink-0 text-bone transition-colors group-hover:text-phosphor" />
          <span>
            <span className="block text-xs text-ash">Source on GitHub</span>
            <span className="block whitespace-nowrap font-mono text-xs font-semibold sm:text-sm text-bone">
              {PROJECT_INFO.repositoryLabel}
            </span>
          </span>
          <ArrowUpRight
            aria-hidden="true"
            className="ml-auto h-5 w-5 shrink-0 text-ash transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-phosphor"
          />
        </a>
      </header>

      <div className="grid gap-10 border-t border-bone/15 pt-8 lg:grid-cols-2">
        <section aria-labelledby="about-team">
          <h2 id="about-team" className="text-sm text-ash">
            Team name
          </h2>
          <p className="mt-1 font-display text-5xl font-bold uppercase tracking-wide text-phosphor sm:text-6xl">
            {PROJECT_INFO.team.name}
          </p>
          <h3 className="mt-6 text-sm text-ash">Members</h3>
          <ul className="mt-2 grid grid-cols-2 gap-px border border-bone/15 bg-bone/15">
            {PROJECT_INFO.team.members.map((member) => (
              <li key={member} className="bg-panel px-4 py-3.5 text-lg font-semibold text-bone">
                {member}
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="about-project">
          <h2 id="about-project" className="text-sm text-ash">
            Project
          </h2>
          <dl className="mt-2 divide-y divide-bone/10 border-y border-bone/10">
            {PROJECT_FACTS.map(([label, value]) => (
              <div key={label} className="grid gap-1 py-3.5 sm:grid-cols-[11rem_minmax(0,1fr)]">
                <dt className="text-sm text-ash">{label}</dt>
                <dd className="text-sm font-medium text-bone">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      </div>

      <section aria-labelledby="about-workflow">
        <h2 id="about-workflow" className="font-display text-2xl font-bold text-bone">
          Three-stage workflow
        </h2>
        <ol className="mt-4 grid gap-px border border-bone/15 bg-bone/15 md:grid-cols-3">
          {WORKFLOW_STAGES.map((stage) => (
            <li key={stage.step} className="bg-panel p-5">
              <span className="font-display text-4xl font-bold text-phosphor">{stage.step}</span>
              <h3 className="mt-2 text-base font-semibold text-bone">{stage.title}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-sand">{stage.description}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="about-principles">
        <h2 id="about-principles" className="font-display text-2xl font-bold text-bone">
          Evidence principles
        </h2>
        <ul className="mt-4 divide-y divide-bone/10 border-y border-bone/10">
          {PRINCIPLES.map((principle) => (
            <li
              key={principle.text}
              className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm text-bone"
            >
              {principle.text}
              <FeatureStatusBadge feature={principle.feature} />
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="about-status">
        <h2 id="about-status" className="font-display text-2xl font-bold text-bone">
          What is finished, and what is not
        </h2>
        <p className="mt-1.5 max-w-2xl text-sm text-sand">
          The same labels appear beside each feature throughout the console.
        </p>
        <div className="mt-5 flex flex-col gap-8">
          {FEATURE_STATUS_ORDER.map((status) => (
            <div key={status}>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 border-b border-bone/15 pb-2.5">
                <StatusBadge status={status} />
                <p className="text-xs text-ash">{FEATURE_STATUS_MEANING[status]}</p>
              </div>
              <dl className="divide-y divide-bone/10">
                {FEATURE_IDS.filter((id) => FEATURE_STATUS[id].status === status).map((id) => (
                  <div
                    key={id}
                    className="grid gap-1 py-3 md:grid-cols-[17rem_minmax(0,1fr)] md:gap-6"
                  >
                    <dt className="text-sm font-semibold text-bone">{FEATURE_STATUS[id].name}</dt>
                    <dd className="text-sm leading-relaxed text-sand">{FEATURE_STATUS[id].note}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

export default AboutView;
