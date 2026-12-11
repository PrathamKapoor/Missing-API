// Line icons for the landing page, drawn on a 16px grid with a 1.5px stroke.
import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

const base = { xmlns: "http://www.w3.org/2000/svg", fill: "none", viewBox: "0 0 16 16" } as const;
const stroke = {
  stroke: "currentColor",
  strokeLinecap: "round",
  strokeLinejoin: "round",
  strokeWidth: 1.5,
} as const;

/** Wordmark glyph: an orbit with one missing segment and the point that closes it. */
export function MarkIcon(props: IconProps) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" {...props}>
      <path d="M19.4 8.2A8 8 0 1 0 20 12" stroke="#FF6363" strokeWidth="2.4" strokeLinecap="round" />
      <circle cx="12" cy="12" r="3.2" fill="#FF6363" />
      <circle cx="20" cy="12" r="1.6" fill="#fff" />
    </svg>
  );
}

/** Workbench: a bench of two panels. */
export function WorkbenchIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <rect x="1.75" y="2.75" width="12.5" height="9" rx="2" {...stroke} />
      <path {...stroke} d="M6.5 2.75v9M4.5 14.25h7" />
    </svg>
  );
}

export function ArrowRightIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path {...stroke} d="M9.5 4.5 13 8l-3.5 3.5M13 8H3" />
    </svg>
  );
}

export function ArrowUpRightIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path {...stroke} d="M5 11 11 5M6 5h5v5" />
    </svg>
  );
}

export function ChevronIcon({ direction = "right", ...props }: IconProps & { direction?: "left" | "right" }) {
  return (
    <svg {...base} {...props}>
      <path {...stroke} d={direction === "right" ? "m6.5 4 4 4-4 4" : "m9.5 4-4 4 4 4"} />
    </svg>
  );
}

/* Dock icons — one per step of the product loop shown in the showcase. */
export function FrameIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path {...stroke} d="M2 5V3a1 1 0 0 1 1-1h2M11 2h2a1 1 0 0 1 1 1v2M14 11v2a1 1 0 0 1-1 1h-2M5 14H3a1 1 0 0 1-1-1v-2M5.5 8h5" />
    </svg>
  );
}

export function InvestigateIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <circle cx="7" cy="7" r="4.25" {...stroke} />
      <path {...stroke} d="m10.25 10.25 3.5 3.5" />
    </svg>
  );
}

export function GapIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <rect x="1.75" y="3.25" width="5" height="9.5" rx="1.5" {...stroke} />
      <rect x="9.25" y="3.25" width="5" height="9.5" rx="1.5" {...stroke} />
      <path {...stroke} d="M4.25 6v4M11.75 6v4" />
    </svg>
  );
}

export function RepairIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path {...stroke} d="M2.75 4.25h10.5M2.75 8h7M2.75 11.75h4" />
      <circle cx="12.25" cy="11.25" r="1.75" {...stroke} />
    </svg>
  );
}

export function RehearseIcon(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path {...stroke} d="M8 1.75 13.25 4v4c0 3-2.25 5.25-5.25 6.25C5 13.25 2.75 11 2.75 8V4Z" />
      <path {...stroke} d="m5.75 8 1.5 1.5 3-3" />
    </svg>
  );
}

/* Value-key icons. */
export function ScaleIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" {...props}>
      <path d="M12 4v16M6 20h12M5 8h14M5 8l-2.5 6a3 3 0 0 0 5 0ZM19 8l-2.5 6a3 3 0 0 0 5 0Z" />
    </svg>
  );
}
export function TwinIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" {...props}>
      <circle cx="9" cy="12" r="5.5" />
      <circle cx="15" cy="12" r="5.5" />
    </svg>
  );
}
export function UnknownIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.7M12 17h.01" />
    </svg>
  );
}
export function ReplayIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4" />
    </svg>
  );
}

/* Small glyphs for rows, cards and footer. */
export function TerminalIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <rect x="3" y="4.5" width="18" height="15" rx="3" />
      <path d="m7 9.5 3 2.5-3 2.5M12.5 15H17" />
    </svg>
  );
}
export function DocIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M7 3.5h7l4 4v13H7Z" />
      <path d="M14 3.5v4h4M9.5 12h6M9.5 15.5h6" />
    </svg>
  );
}
export function LockIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" {...props}>
      <rect x="5" y="10.5" width="14" height="10" rx="2.5" />
      <path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" />
    </svg>
  );
}
export function GitIcon(props: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" {...props}>
      <circle cx="6" cy="5.5" r="2" />
      <circle cx="6" cy="18.5" r="2" />
      <circle cx="18" cy="9" r="2" />
      <path d="M6 7.5v9M18 11c0 3-3 4-8 5.5" />
    </svg>
  );
}
