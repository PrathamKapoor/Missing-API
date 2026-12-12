import { useEffect, useRef, useState } from "react";
import { Logo } from "../brand/Logo";
import { WorkbenchIcon } from "./Icons";
import { JUDGE, REPO, WORKBENCH } from "./content";
import { useCompactNav } from "./useCompactNav";

// Core in-page destinations, in page order.
const coreLinks = [
  { label: "Example", href: "#example" },
  { label: "Use cases", href: "#uses" },
  { label: "How it works", href: "#how" },
  { label: "FAQ", href: "#faq" },
];
// The rest sit behind "More" on wide screens and in the phone menu.
const moreLinks = [
  { label: "Airline case", href: "#case" },
  { label: "Replay", href: "#replay" },
  { label: "GitHub", href: REPO },
];

export function SiteNav() {
  const [open, setOpen] = useState(false);
  const [more, setMore] = useState(false);
  const bar = useRef<HTMLElement>(null);
  const moreButton = useRef<HTMLButtonElement>(null);
  const morePanel = useRef<HTMLDivElement>(null);
  const compact = useCompactNav(bar);

  useEffect(() => {
    if (!more) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMore(false);
        moreButton.current?.focus();
      }
    };
    const onDown = (e: PointerEvent) => {
      const t = e.target as Node;
      if (!morePanel.current?.contains(t) && !moreButton.current?.contains(t)) setMore(false);
    };
    const onFocus = (e: FocusEvent) => {
      const t = e.target as Node;
      if (!morePanel.current?.contains(t) && !moreButton.current?.contains(t)) setMore(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("focusin", onFocus);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("focusin", onFocus);
    };
  }, [more]);

  return (
    <header className="ma-nav">
      <nav ref={bar} className="ma-nav__bar" aria-label="Main" data-compact={compact}>
        <Logo />
        <div className="ma-nav__links">
          {coreLinks.map((l) => (
            <a key={l.label} href={l.href} className="ma-nav__link">
              {l.label}
            </a>
          ))}
          <button
            ref={moreButton}
            type="button"
            className="ma-nav__link ma-nav__more"
            aria-expanded={more}
            aria-controls="ma-more-menu"
            onClick={() => setMore((v) => !v)}
          >
            More
            <svg viewBox="0 0 12 12" aria-hidden="true">
              <path d="M3 4.5 6 7.5 9 4.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
          </button>
          <div id="ma-more-menu" ref={morePanel} className="ma-nav__more-panel" hidden={!more}>
            {moreLinks.map((l) => (
              <a key={l.label} href={l.href} className="ma-nav__link" onClick={() => setMore(false)}>
                {l.label}
              </a>
            ))}
          </div>
        </div>
        <div className="ma-nav__right">
          <a href={JUDGE} className="ma-nav__link">
            Walkthrough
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
        {[...coreLinks, ...moreLinks, { label: "Interactive walkthrough", href: JUDGE }, { label: "Open the workbench", href: WORKBENCH }].map((l) => (
          <a key={l.label} href={l.href} className="ma-nav__link" onClick={() => setOpen(false)}>
            {l.label}
          </a>
        ))}
      </div>
    </header>
  );
}
