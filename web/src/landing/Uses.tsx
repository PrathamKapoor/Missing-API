import { useId, useRef, useState, type KeyboardEvent } from "react";

/*
 * "What would you check first?": two illustrative situations behind an underlined selector. Each shows what the
 * agent sees and what it cannot tell, then reveals the check that settles it. These are illustrations, not fixtures.
 */

const CASES = [
  {
    id: "delivery",
    tab: "Delivery",
    q: "It says delivered. Where's the parcel?",
    gap: "Tracking can't distinguish a locker delivery from a wrong address.",
    check: "Ask the customer to check the locker before sending a replacement.",
  },
  {
    id: "access",
    tab: "Access",
    q: "Approved yesterday. Still valid today?",
    gap: "An approval can outlive the access it granted.",
    check: "Check scope and expiry. Ask a reviewer if either is unclear.",
  },
] as const;

function DeliveryArt() {
  return (
    <svg viewBox="0 0 320 240" aria-hidden="true" className="ma-uses2__svg">
      {/* building with a locker bank */}
      <path className="ma-uses2__line" d="M40 210 V92 L112 52 L184 92 V210" />
      <path className="ma-uses2__line ma-uses2__dim" d="M24 210 H296" />
      <g className="ma-uses2__line ma-uses2__dim">
        <rect x="62" y="112" width="100" height="78" rx="4" />
        <path d="M95 112 V190 M128 112 V190 M62 138 H162 M62 164 H162" />
      </g>
      <rect className="ma-uses2__accent-fill" x="128" y="138" width="34" height="26" rx="2" />
      {/* the parcel, and the wrong door it might be at */}
      <g className="ma-uses2__line">
        <rect x="222" y="150" width="56" height="44" rx="4" />
        <path d="M222 166 H278 M250 150 V194" />
      </g>
      <path className="ma-uses2__accent ma-uses2__dash" d="M162 151 C196 140 210 132 236 150" />
      <text x="250" y="132" className="ma-uses2__q" textAnchor="middle">?</text>
    </svg>
  );
}

function AccessArt() {
  return (
    <svg viewBox="0 0 320 240" aria-hidden="true" className="ma-uses2__svg">
      {/* an approval badge */}
      <g className="ma-uses2__line">
        <rect x="44" y="64" width="150" height="112" rx="12" />
        <circle cx="86" cy="106" r="18" />
        <path d="M76 106 l7 7 l13 -14" className="ma-uses2__accent" />
        <path d="M120 98 H172 M120 116 H158" className="ma-uses2__dim" />
        <path d="M64 146 H174" className="ma-uses2__dim" />
      </g>
      {/* a clock running past the expiry mark */}
      <g className="ma-uses2__line">
        <circle cx="236" cy="132" r="46" />
        <path d="M236 132 V102 M236 132 L258 144" />
      </g>
      <path className="ma-uses2__accent ma-uses2__dash" d="M236 86 A46 46 0 0 1 280 120" />
      <circle className="ma-uses2__accent-fill" cx="280" cy="120" r="4" />
      <path className="ma-uses2__line ma-uses2__dim" d="M24 210 H296" />
    </svg>
  );
}

export function UseCases() {
  const [sel, setSel] = useState(0);
  const [shown, setShown] = useState(false);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const base = useId();
  const c = CASES[sel];

  const choose = (i: number) => {
    setSel(i);
    setShown(false);
  };
  const onKey = (e: KeyboardEvent<HTMLButtonElement>) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const next = e.key === "Home" ? 0 : e.key === "End" ? CASES.length - 1 : (sel + step + CASES.length) % CASES.length;
    choose(next);
    tabs.current[next]?.focus();
  };

  return (
    <section id="uses" className="ma-uses2" aria-labelledby="uses-title" tabIndex={-1}>
      <div className="ma-uses2__inner">
        <p className="ma-uses2__label">Illustrative use cases</p>
        <h2 id="uses-title">What would you check first?</h2>
        <div className="ma-uses2__tabs" role="tablist" aria-label="Situation">
          {CASES.map((x, i) => (
            <button
              key={x.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              id={`${base}-tab-${x.id}`}
              type="button"
              role="tab"
              className="ma-uses2__tab"
              aria-selected={i === sel}
              aria-controls={`${base}-panel`}
              tabIndex={i === sel ? 0 : -1}
              onClick={() => choose(i)}
              onKeyDown={onKey}
            >
              {x.tab}
            </button>
          ))}
        </div>
        <div
          id={`${base}-panel`}
          key={c.id}
          className="ma-uses2__panel"
          role="tabpanel"
          aria-labelledby={`${base}-tab-${c.id}`}
          data-case={c.id}
        >
          <div className="ma-uses2__art">{c.id === "delivery" ? <DeliveryArt /> : <AccessArt />}</div>
          <div className="ma-uses2__text">
            <h3>{c.q}</h3>
            <p className="ma-uses2__gap">{c.gap}</p>
            <button type="button" className="ma-uses2__reveal" aria-expanded={shown} onClick={() => setShown((v) => !v)}>
              {shown ? "Hide the check" : "What settles it?"}
            </button>
            <p className="ma-uses2__check" hidden={!shown}>
              {c.check}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
