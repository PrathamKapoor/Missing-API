import type { SVGProps } from 'react';

/**
 * The Missing API mark: two paths turn toward each other and stop short of a connection.
 * Drawn on a 24px grid with the landing icons' stroke (1.5 on 16px, so 2.25 here), round caps and joins.
 * public/favicon.svg uses the same paths on a dark tile.
 */
const MARK_PATHS = {
  left: 'M4.5 4.5V9a3 3 0 0 0 3 3h2',
  right: 'M19.5 19.5V15a3 3 0 0 0-3-3h-2',
} as const;

export function BrandMark({ width = 24, height = 24, ...props }: SVGProps<SVGSVGElement>) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" width={width} height={height}
      aria-hidden="true" focusable="false" {...props}>
      <path d={MARK_PATHS.left} stroke="#FF6363" strokeWidth="2.25" strokeLinecap="round" strokeLinejoin="round" />
      <path d={MARK_PATHS.right} stroke="#FFFFFF" strokeWidth="2.25" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** The linked logo both headers use: the mark and the product name, always to the landing page. */
export function Logo({ className = '' }: { className?: string }) {
  return (
    <a href="/" className={`ma-nav__logo ma-wordmark ${className}`.trim()} aria-label="The Missing API, home">
      <BrandMark />
      <span>Missing API</span>
    </a>
  );
}
