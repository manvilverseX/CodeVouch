import { CheckCircle2, Construction, FlaskConical } from 'lucide-react';
import {
  FEATURE_STATUS,
  FEATURE_STATUS_LABEL,
  type FeatureId,
  type FeatureStatus,
} from '@/data/feature-status';

const STATUS_STYLE: Record<FeatureStatus, { classes: string; icon: typeof CheckCircle2 }> = {
  implemented: { classes: 'border-phosphor/40 bg-ok-bg text-phosphor', icon: CheckCircle2 },
  experimental: { classes: 'border-sodium/45 bg-warn-bg text-sodium', icon: FlaskConical },
  under_development: {
    classes: 'border-dashed border-cobalt/60 bg-cobalt/10 text-cobalt',
    icon: Construction,
  },
};

/** Status pill. Icon and border style differ as well as colour, so it reads without colour vision. */
export function StatusBadge({ status }: { status: FeatureStatus }) {
  const { classes, icon: Icon } = STATUS_STYLE[status];
  return (
    <span
      className={`inline-flex w-fit shrink-0 items-center gap-1 whitespace-nowrap rounded-sm border px-2 py-0.5 text-[11px] font-medium ${classes}`}
    >
      <Icon aria-hidden="true" className="h-3 w-3" />
      {FEATURE_STATUS_LABEL[status]}
    </span>
  );
}

/** Status pill for a registered feature; the note is available on hover and to screen readers. */
export function FeatureStatusBadge({ feature }: { feature: FeatureId }) {
  const entry = FEATURE_STATUS[feature];
  return (
    <span title={`${entry.name}: ${entry.note}`}>
      <StatusBadge status={entry.status} />
    </span>
  );
}

/** Status pill with its limitation written out, for use right beside the feature it describes. */
export function FeatureStatusNote({ feature }: { feature: FeatureId }) {
  const entry = FEATURE_STATUS[feature];
  return (
    <div className="flex flex-col gap-1.5 text-xs leading-relaxed text-sand sm:flex-row sm:items-start sm:gap-2.5">
      <StatusBadge status={entry.status} />
      <p>
        <span className="font-semibold text-bone">{entry.name}.</span> {entry.note}
      </p>
    </div>
  );
}

export default FeatureStatusBadge;
