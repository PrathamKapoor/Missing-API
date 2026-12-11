import { useState } from "react";
import { JUDGE } from "./content";
import { ShaderField } from "./ShaderField";

/*
 * The homepage's opening explanation. The refund, parcel and access stories are ILLUSTRATIVE: they are not fixtures,
 * the verifier never ran on them, and the page labels them that way. The airline case below them (and /judge) is
 * the one example the product actually computes.
 */

const REFUND = [
  {
    id: "a",
    name: "It went through",
    happened: "The processor paid the refund, then the reply timed out on the way back.",
    retry: { good: false, text: "Pays the customer twice" },
    skip: { good: true, text: "Customer is paid once" },
    record: "Settled",
    action: "Don't retry. Tell the customer it's on its way.",
  },
  {
    id: "b",
    name: "It never arrived",
    happened: "The request timed out before the processor received it.",
    retry: { good: true, text: "Customer is paid once" },
    skip: { good: false, text: "Customer is never paid" },
    record: "No settlement",
    action: "Retry the refund once.",
  },
] as const;

function Outcome({ label, good, text }: { label: string; good: boolean; text: string }) {
  return (
    <div className="ma-story__outcome" data-good={good}>
      <dt>{label}</dt>
      <dd>
        <span aria-hidden="true">{good ? "✓" : "✕"}</span>
        <span className="ma-sr">{good ? "Right: " : "Wrong: "}</span>
        {text}
      </dd>
    </div>
  );
}

export function RefundExample() {
  const [checked, setChecked] = useState(false);
  return (
    <section id="example" className="ma-story ma-has-wash" aria-labelledby="example-title" tabIndex={-1}>
      <ShaderField kind="grainient" tone="wash" className="ma-wash ma-story__wash" />
      <div className="ma-story__inner">
        <span className="ma-kicker">Example · an illustrative story, not a computed case</span>
        <ol className="ma-story__scene" aria-label="What happened">
          <li>A customer is waiting for a refund.</li>
          <li>Support sends the refund to the payment processor.</li>
          <li>
            The processor answers: <b>timeout</b>.
          </li>
        </ol>
        <h2 id="example-title" className="ma-story__q">
          Would you retry the refund?
        </h2>
        <p className="ma-story__lead">
          Support sees the same thing either way: a request sent and a timeout. Behind it are two different situations.
        </p>

        <div className="ma-story__pair">
          {REFUND.map((s, i) => (
            <article key={s.id} className="ma-story__card" aria-labelledby={`refund-${s.id}`}>
              <span className="ma-story__n">Situation {i + 1}</span>
              <h3 id={`refund-${s.id}`}>{s.name}</h3>
              <p>{s.happened}</p>
              <dl className="ma-story__outcomes">
                <Outcome label="If you retry" {...s.retry} />
                <Outcome label="If you skip" {...s.skip} />
              </dl>
              <div className="ma-story__resolve" hidden={!checked}>
                <span className="ma-story__rlabel">Settlement record</span>
                <b>{s.record}</b>
                <span className="ma-story__action">{s.action}</span>
              </div>
            </article>
          ))}
        </div>

        <div className="ma-story__check">
          <button type="button" className="ma-btn-light" aria-pressed={checked} onClick={() => setChecked((v) => !v)}>
            {checked ? "Hide the settlement record" : "Check the existing settlement record"}
          </button>
          <p aria-live="polite">
            {checked
              ? "The record differs between the two situations, so one existing lookup settles the decision. No new integration is needed."
              : "The company already keeps a settlement record. The support agent just isn't allowed to look at it yet."}
          </p>
        </div>

        <p className="ma-story__foot">
          This refund story is an illustration. The airline walkthrough runs the real verifier on a synthetic case.{" "}
          <a href={JUDGE} className="ma-case__link">
            Try the interactive walkthrough →
          </a>
        </p>
      </div>
    </section>
  );
}

const USES = [
  {
    id: "parcel",
    title: "A parcel marked delivered",
    rows: [
      ["Who decides", "A support assistant handling a missing-parcel claim."],
      ["What they can see", "Carrier tracking says “delivered” to the customer's address."],
      ["What they can't tell", "Whether the parcel is in the building's locker or was left at the wrong address. Tracking looks the same for both."],
      ["What lets them act", "Ask the customer for specific evidence, such as a check of the building locker, before deciding whether to send a replacement."],
    ],
    outcome: "Ask a person",
  },
  {
    id: "access",
    title: "A contractor asks for access",
    rows: [
      ["Who decides", "An IT assistant handling an access request."],
      ["What they can see", "The access record says “approved”."],
      ["What they can't tell", "Whether that approval is still valid or has already expired."],
      ["What lets them act", "The approval's scope and expiry date, or a reviewer's confirmation, before it grants anything."],
    ],
    outcome: "Look up the scope, or ask a reviewer",
  },
] as const;

export function UseCases() {
  return (
    <section id="uses" className="ma-uses" aria-labelledby="uses-title" tabIndex={-1}>
      <div className="ma-uses__inner">
        <span className="ma-kicker">Where you would use it · illustrative use cases</span>
        <h2 id="uses-title">The same question shows up everywhere an agent acts.</h2>
        <div className="ma-uses__grid">
          {USES.map((u) => (
            <article key={u.id} className="ma-uses__card" aria-labelledby={`use-${u.id}`}>
              <h3 id={`use-${u.id}`}>{u.title}</h3>
              <dl>
                {u.rows.map(([k, v]) => (
                  <div key={k} data-k={k}>
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              <p className="ma-uses__outcome">
                <span>Outcome</span> {u.outcome}
              </p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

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
