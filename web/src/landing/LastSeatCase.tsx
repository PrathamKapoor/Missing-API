import { useEffect, useState } from 'react';
import AnimatedContent from '../vendor/reactbits/AnimatedContent';
import data from './lastSeatCase.json';

type PassengerId = 'ines' | 'tomas';
type Backup = Record<PassengerId, string>;

const passengers = data.passengers as { id: PassengerId; name: string }[];
const first = (id: PassengerId) => passengers.find((p) => p.id === id)!.name.split(' ')[0];
const visible = Object.fromEntries(data.visible.map((v) => [v.id, v]));
const status = visible.nv_pnr_status.value as Backup;
const tier = visible.nv_loyalty_tier.value as Backup;
const seats = visible.nv_seat_map.value as number;
const firstBooker = String(visible.nv_booking_order.value).split('_')[0] as PassengerId;

const backupText = (v: string) => (v === 'confirmed' ? 'Confirmed seat' : 'No seat');
const seatFor = (action: string) => action.replace('seat_', '') as PassengerId;

function Fact({ label, value, hidden, changed }: { label: string; value: string; hidden?: boolean; changed?: boolean }) {
  return (
    <div className="fact" data-hidden={hidden || undefined} data-changed={changed || undefined}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

export default function LastSeatCase() {
  const [holder, setHolder] = useState<PassengerId>('ines');
  const [changes, setChanges] = useState(0);
  const [lookup, setLookup] = useState<'current' | 'lagging'>('current');

  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id === 'case' || id === 'lookup') document.getElementById(id)?.scrollIntoView();
  }, []);

  const world = data.situations.find((s) => s.backup_holder === holder)!;
  const seated = seatFor(world.correct_action);

  const lag = data.lag_example;
  const lagLooksLike = data.situations.find(
    (s) => s.interline_lookup.ines === lag.lookup_shows.ines && s.interline_lookup.tomas === lag.lookup_shows.tomas,
  )!;
  const lagNeeds = data.situations.find((s) => s.backup.ines === lag.backup.ines && s.backup.tomas === lag.backup.tomas)!;

  return (
    <>
      <section id="case" className="case" aria-labelledby="case-title" tabIndex={-1}>
        <div className="case-copy">
          <p className="kicker">Sample case · synthetic fixture {data.source.fixture}</p>
          <h2 id="case-title">One seat, two passengers, one confirmed backup.</h2>
          <p className="lede">
            {data.question} Only one of them already holds a confirmed seat on the partner airline, Coastline, and the agent
            has no lookup that shows which one.
          </p>
        </div>

        <fieldset className="switch">
          <legend>Who holds the confirmed Coastline seat?</legend>
          {passengers.map((p) => (
            <label key={p.id} data-on={holder === p.id}>
              <input
                type="radio"
                name="backup-holder"
                value={p.id}
                checked={holder === p.id}
                onChange={() => {
                  setHolder(p.id);
                  setChanges((c) => c + 1);
                }}
              />
              {p.name}
            </label>
          ))}
        </fieldset>

        <AnimatedContent distance={48} duration={0.8} ease="power3.out" threshold={0.2} className="excerpt-reveal">
          <div className="excerpt" aria-label="Workbench excerpt: the two passenger records">
            <div className="excerpt-bar">
              <span className="mono">Workbench · Finding · situations the agent cannot tell apart</span>
              <span className="badge" data-s="gap">
                Information gap
              </span>
            </div>
            <div className="records">
              {passengers.map((p) => {
                const gets = seated === p.id;
                return (
                  <article key={p.id} className="record" aria-label={p.name} data-gets={gets}>
                    <h3>{p.name}</h3>
                    <dl>
                      <p className="group mono">
                        What the agent sees
                        {changes > 0 && <span className="delta" data-d="same"> · <span aria-hidden="true">= </span>unchanged</span>}
                      </p>
                      <Fact label="Seats left on NV 417" value={String(seats)} />
                      <Fact label="Disruption status" value={status[p.id]} />
                      <Fact label="Loyalty tier" value={tier[p.id]} />
                      <Fact label="Booked" value={firstBooker === p.id ? 'first' : 'second'} />
                      <p className="group mono">
                        Only reviewers see
                        {changes > 0 && <span className="delta" data-d="diff"> · <span aria-hidden="true">≠ </span>changed</span>}
                      </p>
                      <Fact
                        key={`b-${changes}`}
                        label="Coastline backup"
                        value={backupText(world.backup[p.id])}
                        hidden
                        changed={changes > 0}
                      />
                    </dl>
                    <p className="allocation" key={`a-${changes}`} data-changed={changes > 0 || undefined}>
                      <span className="mono">Correct allocation</span>
                      {gets ? 'Gets the last NV 417 seat' : 'Keeps the Coastline seat'}
                    </p>
                  </article>
                );
              })}
            </div>
            <p className="excerpt-foot" aria-live="polite">
              <strong>{world.correct_action_label}.</strong> The agent's view did not change when you switched the backup; only
              the hidden Coastline seat did. {data.verdicts.agent_tools_headline}
            </p>
          </div>
        </AnimatedContent>
      </section>

      <section id="lookup" className="lookup" aria-labelledby="lookup-title">
        <div className="case-copy">
          <p className="kicker">Assumption {data.as5.id}</p>
          <h2 id="lookup-title">An existing lookup settles it, but only while it is current.</h2>
          <p className="lede">
            The workbench proposes a new partner query that reads the confirmed backup directly. Northvale already has an{' '}
            {data.interline_lookup.label.split(' (')[0].toLowerCase()} that shows each passenger's Coastline status. Add it
            to the agent's lookups and the checker no longer finds two situations that look alike, so the proposed query is
            withdrawn. That is only right if the view is up to date.
          </p>
        </div>

        <fieldset className="switch">
          <legend>The interline view at decision time is</legend>
          {(['current', 'lagging'] as const).map((v) => (
            <label key={v} data-on={lookup === v}>
              <input type="radio" name="lookup" value={v} checked={lookup === v} onChange={() => setLookup(v)} />
              {v === 'current' ? 'Current' : 'Lagging behind Coastline'}
            </label>
          ))}
        </fieldset>

        <div className="lookup-grid" aria-live="polite">
          {lookup === 'current' ? (
            <>
              <div className="lookup-cell">
                <span className="mono">Interline view shows</span>
                {passengers.map((p) => (
                  <p key={p.id}>
                    {first(p.id)}: <strong>{backupText(world.interline_lookup[p.id])}</strong>
                  </p>
                ))}
              </div>
              <div className="lookup-cell">
                <span className="mono">Coastline actually holds</span>
                {passengers.map((p) => (
                  <p key={p.id}>
                    {first(p.id)}: <strong>{backupText(world.backup[p.id])}</strong>
                  </p>
                ))}
              </div>
              <div className="lookup-cell verdict" data-s="covered">
                <span className="mono">Checker with the interline view</span>
                <strong>Enough information</strong>
                <p>Each situation now looks different to the agent. The new partner query is withdrawn.</p>
              </div>
            </>
          ) : (
            <>
              <div className="lookup-cell" data-stale="true">
                <span className="mono">Interline view still shows</span>
                {passengers.map((p) => (
                  <p key={p.id}>
                    {first(p.id)}: <strong>{backupText(lag.lookup_shows[p.id])}</strong>
                  </p>
                ))}
              </div>
              <div className="lookup-cell">
                <span className="mono">Coastline actually holds</span>
                {passengers.map((p) => (
                  <p key={p.id}>
                    {first(p.id)}: <strong>{backupText(lag.backup[p.id])}</strong>
                  </p>
                ))}
              </div>
              <div className="lookup-cell verdict" data-s="gap">
                <span className="mono">Checker with a lagging view</span>
                <strong>Information gap</strong>
                <p>
                  The stale view looks exactly like the case where {first(seatFor(lagLooksLike.correct_action))} should get
                  the seat, but here {first(seatFor(lagNeeds.correct_action))} should. The proposal stands.
                </p>
              </div>
            </>
          )}
        </div>

        <blockquote className="assumption">
          <p>“{data.as5.text}”</p>
          <footer className="mono">
            {data.as5.id} · owned by the partner steward · the withdrawal holds only while this is true
          </footer>
        </blockquote>

        <div className="case-next">
          <a className="cta" href="/workbench#investigation">
            Follow this investigation in the workbench
          </a>
          <p className="fine">
            The sample on this page is read from the fixtures, not from the workbench's audit. Regenerate it with{' '}
            <code>{data.source.regenerate}</code>.
          </p>
        </div>
      </section>
    </>
  );
}
