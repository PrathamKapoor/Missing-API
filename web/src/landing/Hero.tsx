import { HeroCanvas } from "./HeroCanvas";
import { ArrowRightIcon, WorkbenchIcon } from "./Icons";
import { JUDGE, WORKBENCH } from "./content";

/** The closing call to action: the workbench button and how the demo runs. */
export function WorkbenchBlock() {
  return (
    <>
      <a href={WORKBENCH} className="ma-btn-light">
        <WorkbenchIcon />
        Open the workbench
      </a>
      <p className="ma-hero__meta">Recorded mode by default · no API key</p>
      <a href="#case" className="ma-hero__meta">
        See the last-seat case
      </a>
    </>
  );
}

// ?hero=fan|ribbon|strokes renders another reviewed composition, for side-by-side review.
const reviewVariant = () =>
  typeof window === "undefined" ? undefined : new URLSearchParams(window.location.search).get("hero") ?? undefined;

export function Hero() {
  return (
    <section className="ma-hero" data-hero-variant={reviewVariant()}>
      <div className="ma-hero__canvas">
        <HeroCanvas />
      </div>
      <div className="ma-hero__content">
        <div className="ma-hero__group" data-hero-group>
          <h1>
            <span className="ma-hero__line">Could the agent</span>{" "}
            <span className="ma-hero__line">have known?</span>
          </h1>
          <p className="ma-hero__sub">
            Find out what your AI could see, what it missed, and which check would have changed the decision.
          </p>
          <div className="ma-hero__actions">
            <a href={JUDGE} className="ma-btn-light ma-hero__primary">
              Try the walkthrough
              <ArrowRightIcon />
            </a>
            <a href={WORKBENCH} className="ma-hero__quiet">
              Open workbench
            </a>
          </div>
          <p className="ma-hero__note">Recorded mode by default · no API key</p>
        </div>
      </div>
    </section>
  );
}
