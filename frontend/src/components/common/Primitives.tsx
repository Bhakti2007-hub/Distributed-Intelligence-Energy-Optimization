import React from 'react';
import { AlertCircle, CheckCircle2, Info, Loader2 } from 'lucide-react';

export function SectionHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between border-b border-[rgba(169,155,184,0.14)] pb-4 mb-6">
      <div>
        {eyebrow && (
          <div className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#E7B65B] mb-1">
            {eyebrow}
          </div>
        )}
        <h1 className="font-display text-2xl font-semibold tracking-tight text-[#E9E4EE]">
          {title}
        </h1>
        {description && (
          <p className="text-sm text-[#A99BB8] mt-1 max-w-2xl">{description}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}

export function MetricTile({
  label,
  value,
  unit,
  sublabel,
  accent = 'default',
  icon,
}: {
  label: string;
  value: string | number;
  unit?: string;
  sublabel?: string;
  accent?: 'default' | 'coral' | 'amber' | 'mint';
  icon?: React.ReactNode;
}) {
  const accentColor =
    accent === 'coral'
      ? 'text-[#F07861]'
      : accent === 'amber'
        ? 'text-[#E7B65B]'
        : accent === 'mint'
          ? 'text-[#7FD1AE]'
          : 'text-[#E9E4EE]';

  const barColor =
    accent === 'coral'
      ? 'bg-[#F07861]'
      : accent === 'amber'
        ? 'bg-[#E7B65B]'
        : accent === 'mint'
          ? 'bg-[#7FD1AE]'
          : 'bg-[#A99BB8]/40';

  return (
    <div className="orbit-panel p-4 relative overflow-hidden">
      <div className={`absolute top-0 left-0 right-0 h-[2px] ${barColor} opacity-80`} />
      <div className="flex items-start justify-between gap-2 mb-2">
        <span className="font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#A99BB8]">
          {label}
        </span>
        {icon && <span className="text-[#A99BB8]">{icon}</span>}
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className={`font-display text-2xl font-semibold tracking-tight ${accentColor}`}>
          {value}
        </span>
        {unit && <span className="font-mono-tech text-xs text-[#A99BB8]">{unit}</span>}
      </div>
      {sublabel && <div className="text-xs text-[#A99BB8]/85 mt-1">{sublabel}</div>}
    </div>
  );
}

export function StatusBadge({
  tone = 'neutral',
  children,
}: {
  tone?: 'coral' | 'amber' | 'mint' | 'neutral' | 'danger';
  children: React.ReactNode;
}) {
  const styles: Record<string, string> = {
    coral: 'bg-[#F07861]/15 text-[#F07861] border-[#F07861]/30',
    amber: 'bg-[#E7B65B]/15 text-[#E7B65B] border-[#E7B65B]/30',
    mint: 'bg-[#7FD1AE]/15 text-[#7FD1AE] border-[#7FD1AE]/30',
    neutral: 'bg-[#30263A] text-[#A99BB8] border-[rgba(169,155,184,0.22)]',
    danger: 'bg-red-500/15 text-red-300 border-red-400/30',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full border font-mono-tech text-[10px] uppercase tracking-wider ${styles[tone]}`}
    >
      {children}
    </span>
  );
}

export function LoadingPanel({ message = 'Loading telemetry...' }: { message?: string }) {
  return (
    <div className="orbit-panel p-10 flex flex-col items-center justify-center gap-3 text-[#A99BB8]">
      <Loader2 className="w-6 h-6 animate-spin text-[#F07861]" />
      <span className="font-mono-tech text-xs uppercase tracking-widest">{message}</span>
    </div>
  );
}

export function Banner({
  tone = 'info',
  title,
  message,
  onDismiss,
}: {
  tone?: 'info' | 'error' | 'success' | 'warning';
  title?: string;
  message: string;
  onDismiss?: () => void;
}) {
  const cfg = {
    info: {
      cls: 'bg-[#211A29] border-[rgba(169,155,184,0.25)] text-[#E9E4EE]',
      icon: <Info className="w-4 h-4 text-[#E7B65B] shrink-0 mt-0.5" />,
    },
    warning: {
      cls: 'bg-[#E7B65B]/10 border-[#E7B65B]/35 text-[#E9E4EE]',
      icon: <AlertCircle className="w-4 h-4 text-[#E7B65B] shrink-0 mt-0.5" />,
    },
    error: {
      cls: 'bg-[#F07861]/12 border-[#F07861]/40 text-[#E9E4EE]',
      icon: <AlertCircle className="w-4 h-4 text-[#F07861] shrink-0 mt-0.5" />,
    },
    success: {
      cls: 'bg-[#7FD1AE]/10 border-[#7FD1AE]/35 text-[#E9E4EE]',
      icon: <CheckCircle2 className="w-4 h-4 text-[#7FD1AE] shrink-0 mt-0.5" />,
    },
  }[tone];

  return (
    <div className={`border rounded-lg px-4 py-3 flex items-start gap-3 text-sm ${cfg.cls}`}>
      {cfg.icon}
      <div className="flex-1 min-w-0">
        {title && <div className="font-medium text-[#E9E4EE] mb-0.5">{title}</div>}
        <div className="text-[#A99BB8] text-xs leading-relaxed">{message}</div>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs font-mono-tech text-[#A99BB8] hover:text-[#E9E4EE]"
        >
          DISMISS
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="orbit-panel p-10 text-center flex flex-col items-center justify-center gap-2">
      <div className="w-10 h-10 rounded-full border border-[rgba(169,155,184,0.28)] flex items-center justify-center mb-1">
        <div className="w-2.5 h-2.5 rounded-full bg-[#E7B65B]/70" />
      </div>
      <h3 className="font-display text-base font-medium text-[#E9E4EE]">{title}</h3>
      <p className="text-xs text-[#A99BB8] max-w-md">{description}</p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function SimulationNotice() {
  return (
    <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-md border border-[#E7B65B]/30 bg-[#E7B65B]/8 font-mono-tech text-[10px] uppercase tracking-[0.12em] text-[#E7B65B]">
      <span className="w-1.5 h-1.5 rounded-full bg-[#E7B65B]" />
      Simulated Estimates — Not Physical Hardware Telemetry
    </div>
  );
}
