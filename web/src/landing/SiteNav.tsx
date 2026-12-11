import { useState } from "react";
import { MarkIcon, WorkbenchIcon } from "./Icons";
import { REPO, WORKBENCH } from "./content";

// Nine in-page destinations, in page order.
export const navLinks = [
  { label: "Loop", href: "#loop" },
  { label: "Proof", href: "#principles" },
  { label: "Modules", href: "#components" },
  { label: "Modes", href: "#modes" },
  { label: "Results", href: "#verdicts" },
  { label: "Replay", href: "#replay" },
  { label: "Withdraw", href: "#withdrawal" },
  { label: "Case", href: "#case" },
  { label: "Diagram", href: "#architecture" },
];

export function SiteNav() {
  const [open, setOpen] = useState(false);
  return (
    <header className="ma-nav">
      <nav className="ma-nav__bar" aria-label="Main">
        <a href="/" className="ma-nav__logo ma-wordmark" aria-label="The Missing API home">
          <MarkIcon width={24} height={24} />
          <span>Missing API</span>
        </a>
        <div className="ma-nav__links">
          {navLinks.map((l) => (
            <a key={l.label} href={l.href} className="ma-nav__link">
              {l.label}
            </a>
          ))}
        </div>
        <div className="ma-nav__right">
          <a href={REPO} className="ma-nav__link">
            GitHub
          </a>
          <a href={WORKBENCH} className="ma-btn-light">
            <WorkbenchIcon />
            Workbench
          </a>
        </div>
        <button
          type="button"
          className="ma-nav__burger"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls="ma-mobile-menu"
          onClick={() => setOpen((v) => !v)}
        >
          <span />
          <span />
          <span />
        </button>
      </nav>
      <div id="ma-mobile-menu" className="ma-nav__sheet" data-open={open}>
        {/* The hero's workbench button is hidden on phones, so the menu carries it. */}
        {[...navLinks, { label: "GitHub", href: REPO }, { label: "Open the workbench", href: WORKBENCH }].map((l) => (
          <a key={l.label} href={l.href} className="ma-nav__link" onClick={() => setOpen(false)}>
            {l.label}
          </a>
        ))}
      </div>
    </header>
  );
}
