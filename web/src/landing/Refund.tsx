import { useEffect, useRef, useState } from "react";
import { JUDGE } from "./content";
import { ShaderField } from "./ShaderField";

/*
 * The refund decision as one diagram: a transaction line reaches a timeout and splits into two possible
 * histories. "Check settlement" shows how an authorised ledger lookup tells them apart. The story is synthetic.
 * It is called computed only after /api/judge/refund answers, using the verifier's actual responses.
 */

type Evidence = "hidden" | "current" | "timeout";
type Answer = { verdict: string; headline: string; fixture: string; synthetic: boolean; computed: boolean; fallback: string; cross_check?: { agrees?: boolean } };
type Computed = { status: "idle" } | { status: "loading" } | { status: "error" } | { status: "ok"; hidden: Answer; current: Answer };

const VERDICT: Record<string, string> = {
  INFORMATION_GAP: "Information gap",
  SUFFICIENT: "Sufficient",
  UNKNOWN: "Unknown",
};

async function ask(evidence: Evidence): Promise<Answer> {
  const r = await fetch(`/api/judge/refund?evidence=${evidence}`, { headers: { Accept: "application/json" } });
  if (!r.ok) throw new Error(String(r.status));
  const a = (await r.json()) as Answer;
  if (!a || a.computed !== true || a.synthetic !== true || !(a.verdict in VERDICT)) throw new Error("unexpected answer");
  return a;
}

const BRANCHES = [
  {
    id: "paid",
    name: "Already paid",
    risk: "Retrying could pay twice.",
    ledger: "Settled",
    act: "Mark it settled. Don't retry.",
  },
  {
    id: "unpaid",
    name: "Never received",
    risk: "Doing nothing could leave the customer unpaid.",
    ledger: "Not settled",
    act: "Retry the refund once.",
  },
] as const;

export function RefundExample() {
  const [checked, setChecked] = useState(false);
  const [computed, setComputed] = useState<Computed>({ status: "idle" });
  const [outage, setOutage] = useState<Answer | "loading" | "error" | null>(null);
  const [play, setPlay] = useState(false);
  const fig = useRef<HTMLElement>(null);

  // One pulse runs down the line and through the fork the first time the diagram comes into view.
  useEffect(() => {
    const el = fig.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setPlay(true);
          io.disconnect();
        }
      },
      { threshold: 0.45 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const verify = () => {
    setComputed({ status: "loading" });
    Promise.all([ask("hidden"), ask("current")])
      .then(([hidden, current]) => setComputed({ status: "ok", hidden, current }))
      .catch(() => setComputed({ status: "error" }));
  };

  const toggle = () => {
    if (checked) {
      setChecked(false);
      setOutage(null);
      return;
    }
    setChecked(true);
    if (computed.status !== "ok") verify();
  };

  const checkOutage = () => {
    setOutage("loading");
    ask("timeout")
      .then((a) => setOutage(a))
      .catch(() => setOutage("error"));
  };

  return (
    <section id="example" className="ma-refund ma-has-wash" aria-labelledby="example-title" tabIndex={-1}>
      <ShaderField kind="grainient" tone="wash" className="ma-wash ma-refund__wash" />
      <div className="ma-refund__inner">
        <p className="ma-refund__label">Synthetic example</p>
        <h2 id="example-title">Would you retry the refund?</h2>
        <p className="ma-refund__lead">The payment processor timed out. The customer is still waiting.</p>

        <figure ref={fig} className="ma-refund__fig" data-checked={checked} data-play={play}>
          <p className="ma-refund__start">Refund sent to the processor</p>
          <div className="ma-refund__diagram" aria-hidden="true">
            <svg className="ma-refund__lines ma-refund__lines--wide" viewBox="0 0 1000 300" preserveAspectRatio="none">
              <path className="ma-refund__path" d="M500 0 V112" />
              <path className="ma-refund__path" d="M500 112 C500 196 250 170 250 252 V300" />
              <path className="ma-refund__path" d="M500 112 C500 196 750 170 750 252 V300" />
              <path className="ma-refund__pulse ma-refund__pulse--trunk" pathLength="100" d="M500 0 V112" />
              <path className="ma-refund__pulse ma-refund__pulse--branch" pathLength="100" d="M500 112 C500 196 250 170 250 252 V300" />
              <path className="ma-refund__pulse ma-refund__pulse--branch" pathLength="100" d="M500 112 C500 196 750 170 750 252 V300" />
              <path className="ma-refund__ledger" d="M90 232 H910" />
            </svg>
            <svg className="ma-refund__lines ma-refund__lines--tall" viewBox="0 0 100 600" preserveAspectRatio="none">
              <path className="ma-refund__path" d="M12 0 V600" />
              <path className="ma-refund__pulse ma-refund__pulse--trunk" pathLength="100" d="M12 0 V600" />
            </svg>
            <span className="ma-refund__node">
              <span className="ma-refund__dot" />
              Timeout
            </span>
            <span className="ma-refund__ledger-label">Settlement ledger · authorised lookup</span>
          </div>
          <div className="ma-refund__branches">
            {BRANCHES.map((b) => (
              <div key={b.id} className="ma-refund__branch" data-branch={b.id}>
                <h3 id={`refund-${b.id}`}>{b.name}</h3>
                <p>{b.risk}</p>
                <div className="ma-refund__resolve" hidden={!checked}>
                  <span>
                    If the ledger shows <b>{b.ledger}</b>
                  </span>
                  <span className="ma-refund__act">{b.act}</span>
                </div>
              </div>
            ))}
          </div>
          <figcaption className="ma-sr">
            A refund was sent to the payment processor and the reply timed out. Two histories fit what support can
            see. Already paid: retrying could pay twice. Never received: doing nothing could leave the customer
            unpaid. An authorised lookup of the existing settlement ledger tells them apart: if it shows settled, mark
            the refund settled and don&apos;t retry; if it shows not settled, retry once.
          </figcaption>
        </figure>

        <div className="ma-refund__check">
          <button type="button" className="ma-btn-light" aria-pressed={checked} onClick={toggle}>
            {checked ? "Reset" : "Check settlement"}
          </button>
          <div className="ma-refund__result" aria-live="polite">
            {!checked && <p>The company already keeps a settlement ledger. The support agent isn&apos;t allowed to read it yet.</p>}
            {checked && computed.status === "loading" && <p>Asking the verifier…</p>}
            {checked && computed.status === "error" && (
              <p>
                The verifier service didn&apos;t answer, so this stays an illustration. That is a service problem, not a
                modelled ledger outage.{" "}
                <button type="button" className="ma-refund__link" onClick={verify}>
                  Try again
                </button>
              </p>
            )}
            {checked && computed.status === "ok" && (
              <>
                <p className="ma-refund__computed">
                  Computed by the verifier on this synthetic case: without the ledger,{" "}
                  <b>{VERDICT[computed.hidden.verdict]}</b>; with the authorised ledger lookup,{" "}
                  <b>{VERDICT[computed.current.verdict]}</b>.
                  {computed.current.cross_check?.agrees ? " Z3 agrees." : ""} One existing lookup settles it, so no new
                  integration is needed.
                </p>
                {outage === null && (
                  <button type="button" className="ma-refund__link" onClick={checkOutage}>
                    What if the ledger is down?
                  </button>
                )}
                {outage === "loading" && <p>Asking the verifier…</p>}
                {outage === "error" && (
                  <p>
                    The verifier service didn&apos;t answer. That is a service problem, not the modelled outage.{" "}
                    <button type="button" className="ma-refund__link" onClick={checkOutage}>
                      Try again
                    </button>
                  </p>
                )}
                {outage && typeof outage === "object" && (
                  <p className="ma-refund__computed">
                    Modelled ledger outage: <b>{VERDICT[outage.verdict]}</b>. Hold the decision. {outage.fallback}
                  </p>
                )}
              </>
            )}
          </div>
        </div>

        <p className="ma-refund__foot">
          No money moves and no real customer is involved. The airline walkthrough runs the same verifier step by step.{" "}
          <a href={JUDGE} className="ma-case__link">
            Try the interactive walkthrough →
          </a>
        </p>
      </div>
    </section>
  );
}
