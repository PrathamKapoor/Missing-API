import { useState } from "react";
import { JUDGE } from "./content";


/*
 * The homepage's opening explanation. The refund, parcel and access stories are ILLUSTRATIVE: they are not fixtures,
 * the verifier never ran on them, and the page labels them that way. The airline case below them (and /judge) is
 * the one example the product actually computes.
 */

const STEPS = [
  ["Define the decision", "Retry the refund, or don't. The policy says the customer is paid exactly once."],
  ["List what the agent may see", "The refund request and the processor's reply. The settlement record exists, but it is not among the agent's tools."],
  ["Compare situations that look identical", "“Paid before the timeout” and “never arrived” look the same to the agent and need opposite actions. That is an information gap."],
  ["Show a reviewer what would help", "Adding the existing settlement lookup tells the two apart. A reviewer checks what it exposes before the agent can use it."],
] as const;

const PAYOFFS = [
  ["Reuse an existing lookup", "The settlement record, or the airline's interline lookup, is already there."],
  ["Ask a person", "One targeted question to an owner clears up what a field means."],
  ["Propose a new integration", "Only when nothing permitted that exists can settle the decision."],
  ["Leave it unresolved", "Some decisions should stay with a person. The record says why."],
] as const;

export function HowItWorks() {
  return (
    <section id="how" className="ma-how" aria-labelledby="how-title" tabIndex={-1}>
      <div className="ma-how__inner">
        <span className="ma-kicker">How Missing API works · using the refund</span>
        <h2 id="how-title">From “the agent got it wrong” to a specific missing fact.</h2>
        <ol className="ma-how__steps">
          {STEPS.map(([t, d], i) => (
            <li key={t}>
              <span className="ma-how__n" aria-hidden="true">
                {String(i + 1).padStart(2, "0")}
              </span>
              <h3>{t}</h3>
              <p>{d}</p>
            </li>
          ))}
        </ol>
        <h3 className="ma-how__sub">What the team can do with the result</h3>
        <ul className="ma-how__pay">
          {PAYOFFS.map(([t, d]) => (
            <li key={t}>
              <b>{t}</b>
              <span>{d}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

const FAQ: { q: string; a: string[] }[] = [
  {
    q: "What does the AI actually add?",
    a: [
      "The investigator, a language model, reads the evidence the agent is allowed to use and works out where it falls short. When the meaning of a field is unclear, it asks the data owner one targeted question instead of guessing.",
      "It never writes the verdict. A deterministic verifier checks every modeled situation, Z3 checks the finding a second time, and a person reviews the assumptions and approves or rejects each proposed change.",
    ],
  },
  {
    q: "What improves for the team?",
    a: [
      "Instead of “the agent got it wrong”, the team gets a specific ambiguity to investigate: these situations look the same to the agent and need different actions. It also gets a candidate way to resolve it, and a record of why that change was proposed, approved or withdrawn.",
      "That should make an investigation shorter and the fix easier to review. This project has not measured time or cost savings.",
    ],
  },
  {
    q: "Can the AI miss something?",
    a: [
      "Yes. The investigator can overlook a source or suggest a repair that doesn't suit the team. The verification result covers only the situations, policy, permissions and assumptions written into the reviewed case. A real situation missing from the case is one the verifier cannot catch.",
    ],
  },
  {
    q: "Does it always recommend a new API?",
    a: [
      "No. Existing lookups come first. In the airline case, an interline lookup the airline already licenses settles the decision, so the proposed partner query is withdrawn. Sometimes one answer from an owner is enough, and sometimes the right outcome is that a person reviews each case. A new integration is one possible outcome, proposed only when nothing permitted that already exists can settle the decision.",
    ],
  },
  {
    q: "What happens when the data is stale?",
    a: [
      "In the airline case, the interline lookup may be up to 120 seconds old. In one modeled situation its answer is only 90 seconds old, inside that limit, and already wrong: Tomas confirmed a Coastline seat and Ines's was cancelled after the view was last updated.",
      "A freshness limit says how old an answer may be. Confirming that the answer still matches the partner's current state is a separate check, recorded in the case as assumption AS-5. The walkthrough's stale option shows the gap coming back.",
    ],
  },
  {
    q: "What happens when the agent gains access to a new lookup?",
    a: [
      "Before it counts, a reviewer checks what data it exposes, which roles can call it, and whether it is fresh and reliable enough for this decision. In the workbench, adding a lookup reruns the verifier, and approvals given for the earlier proposal stop counting.",
    ],
  },
  {
    q: "Which parts of the demo are live?",
    a: [
      "The interactive walkthrough computes the verification result on the server each time you choose an option. The hosted workbench's investigator replays a recorded run; a live Gemini run needs your own API key on your machine.",
      "All examples use synthetic data. The airline, partner and passengers are fictional, and the refund, parcel and access stories on this page are illustrations.",
    ],
  },
];

export function Faq() {
  // The first answer is open on arrival; each question is a heading holding a disclosure button.
  const [open, setOpen] = useState<Set<number>>(() => new Set([0]));
  const toggle = (i: number) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return next;
    });
  return (
    <section id="faq" className="ma-faq" aria-labelledby="faq-title" tabIndex={-1}>
      <div className="ma-faq__inner">
        <span className="ma-kicker">FAQ</span>
        <h2 id="faq-title">Questions a first-time visitor asks.</h2>
        <div className="ma-faq__list">
          {FAQ.map((f, i) => {
            const isOpen = open.has(i);
            return (
              <div key={f.q} className="ma-faq__item" data-open={isOpen}>
                <h3>
                  <button
                    type="button"
                    id={`faq-q${i}`}
                    aria-expanded={isOpen}
                    aria-controls={`faq-a${i}`}
                    onClick={() => toggle(i)}
                  >
                    {f.q}
                    <span className="ma-faq__icon" aria-hidden="true" />
                  </button>
                </h3>
                <div id={`faq-a${i}`} role="region" aria-labelledby={`faq-q${i}`} className="ma-faq__a" hidden={!isOpen}>
                  {f.a.map((p) => (
                    <p key={p.slice(0, 24)}>{p}</p>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
        <p className="ma-faq__more">
          <a href={JUDGE} className="ma-case__link">
            Try the interactive walkthrough →
          </a>
        </p>
      </div>
    </section>
  );
}
