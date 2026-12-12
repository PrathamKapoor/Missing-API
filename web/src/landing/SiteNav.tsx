import { useRef, useState } from "react";
import { Logo } from "../brand/Logo";
import { WorkbenchIcon } from "./Icons";
import { JUDGE, REPO, WORKBENCH } from "./content";
import { useCompactNav } from "./useCompactNav";

// In-page destinations, in page order. The rest of the page is reachable from the footer.
export const navLinks = [
  { label: "Example", href: "#example" },
  { label: "Use cases", href: "#uses" },
  { label: "How it works", href: "#how" },
  { label: "Airline case", href: "#case" },
  { label: "Replay", href: "#replay" },
  { label: "FAQ", href: "#faq" },
];

export function SiteNav() {
  const [open, setOpen] = useState(false);
  const bar = useRef<HTMLElement>(null);
  const compact = useCompactNav(bar);
  return (
    <header className="ma-nav">
      <nav ref={bar} className="ma-nav__bar" aria-label="Main" data-compact={compact}>
        <Logo />
        <div className="ma-nav__links">
          {navLinks.map((l) => (
            <a key={l.label} href={l.href} className="ma-nav__link">
              {l.label}
            </a>
          ))}
        </div>
        <div className="ma-nav__right">
          <a href={JUDGE} className="ma-nav__link">
            Walkthrough
          </a>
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
        {[...navLinks, { label: "GitHub", href: REPO }, { label: "Interactive walkthrough", href: JUDGE }, { label: "Open the workbench", href: WORKBENCH }].map((l) => (
          <a key={l.label} href={l.href} className="ma-nav__link" onClick={() => setOpen(false)}>
            {l.label}
          </a>
        ))}
      </div>
    </header>
  );
}
