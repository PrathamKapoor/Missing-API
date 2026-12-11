import type { ReactNode } from "react";
import { ReplayIcon, ScaleIcon, TwinIcon, UnknownIcon } from "./Icons";

export type KeySpec = {
  w?: number;
  label?: ReactNode;
  top?: string;
  variant?: "center" | "stack" | "value" | "plain";
  glow?: boolean;
  align?: "start" | "end";
};

export function Key({ w = 110, label, top, variant = "plain", glow, align }: KeySpec) {
  const cls = ["ma-key", variant !== "plain" && `ma-key--${variant}`, glow && "ma-key--glow"].filter(Boolean).join(" ");
  return (
    <div
      className={cls}
      style={{ width: w, display: align ? "flex" : undefined, alignItems: align === "end" ? "flex-end" : undefined }}
    >
      {variant === "stack" ? (
        <>
          <span>{top}</span>
          <span>{label}</span>
        </>
      ) : (
        label
      )}
    </div>
  );
}

export function Keyboard({ rows, offsets = [] }: { rows: KeySpec[][]; offsets?: number[] }) {
  return (
    <div className="ma-kb" aria-hidden="true">
      {rows.map((r, i) => (
        <div key={i} className="ma-kb__row" style={offsets[i] ? { marginLeft: offsets[i] } : undefined}>
          {r.map((k, j) => (
            <Key key={j} {...k} />
          ))}
        </div>
      ))}
    </div>
  );
}


const value = (icon: ReactNode, strong: string, rest: string): ReactNode => (
  <>
    {icon}
    <span>
      <strong>{strong}</strong> {rest}
    </span>
  </>
);

/* Values keyboard (section 3): one key per property of a finding. */
export const valuesRows: KeySpec[][] = [
  [
    { w: 110, label: "esc" },
    { w: 110, label: "F1" },
    { w: 110, label: "F2" },
    { w: 110, label: "F3" },
  ],
  [
    { variant: "stack", top: "±", label: "§" },
    { variant: "stack", top: "!", label: "1" },
    { variant: "stack", top: "@", label: "2" },
    { variant: "stack", top: "#", label: "3" },
    { variant: "stack", top: "$", label: "4" },
  ],
  [
    { w: 167, label: "⇥", align: "end" },
    { w: 178, variant: "value", label: value(<ScaleIcon />, "Deterministic.", "The verifier writes it.") },
    { w: 178, variant: "value", label: value(<TwinIcon />, "Independent.", "Z3 checks it again.") },
    { w: 110, variant: "center", label: "E" },
  ],
  [
    { w: 198, variant: "value", label: value(<UnknownIcon />, "Honest.", "Unknown stays Unknown.") },
    { w: 178, variant: "value", label: value(<ReplayIcon />, "Replayable.", "Exit 0 or exit 1.") },
    { w: 110, variant: "center", label: "S" },
    { w: 110, variant: "center", label: "D" },
  ],
  [
    { w: 138, label: "⇧", align: "end" },
    { variant: "stack", top: "~", label: "`" },
    { variant: "center", label: "Z" },
    { variant: "center", label: "X" },
    { variant: "center", label: "C" },
  ],
  [
    { w: 110, label: "fn" },
    { w: 110, label: "" },
    { w: 110, label: "" },
  ],
];

/* CTA keyboard (section 11): full QWERTY with Alt + Space highlighted (generic keys; no vendor logo key). */
const letters = (s: string): KeySpec[] => s.split("").map((c) => ({ variant: "center", label: c }));
export const ctaRows: KeySpec[][] = [
  [
    { variant: "stack", top: "@", label: "2" },
    { variant: "stack", top: "#", label: "3" },
    { variant: "stack", top: "$", label: "4" },
    { variant: "stack", top: "%", label: "5" },
    { variant: "stack", top: "^", label: "6" },
    { variant: "stack", top: "&", label: "7" },
    { variant: "stack", top: "*", label: "8" },
    { variant: "stack", top: "(", label: "9" },
    { variant: "stack", top: ")", label: "0" },
  ],
  [{ w: 167, label: "Tab", align: "end" }, ...letters("QWERTYUIOP")],
  [{ w: 190, label: "Caps Lock", align: "end" }, ...letters("ASDFGHJKL"), { variant: "stack", top: ":", label: ";" }],
  [
    { w: 245, label: "Shift", align: "end" },
    ...letters("ZXCVBNM"),
    { variant: "stack", top: "<", label: "," },
    { variant: "stack", top: ">", label: "." },
    { variant: "stack", top: "?", label: "/" },
  ],
  [
    { w: 110, label: "Ctrl", align: "end" },
    { w: 110, label: "fn" },
    { w: 110, label: "Win", align: "end" },
    { w: 138, label: "Alt", align: "end", glow: true },
    { w: 598, label: "", glow: true },
    { w: 138, label: "Alt", align: "end" },
    { w: 138, label: "Ctrl", align: "end" },
  ],
];
export const ctaOffsets = [244, 120, 50, 0, 0];
