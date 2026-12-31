import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { GLOSSARY, type GlossaryKey } from "../lib/glossary";
import { SOURCES, type SourceKey } from "../lib/sources";
import { Bones } from "./Bones";
import type { Resource } from "../hooks/useResource";

// A word or a value with a plain explanation on hover and on keyboard focus.
function Tip({ title, text, className, children, cell }: { title: string; text: string; className: string; children: ReactNode; cell?: boolean }) {
  const id = useId();
  const ref = useRef<HTMLSpanElement>(null);
  const [pos, setPos] = useState<{ x: number; y: number; below: boolean } | null>(null);
  const show = () => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const below = r.top < 160;
    setPos({ x: Math.min(Math.max(12, r.left), window.innerWidth - 332), y: below ? r.bottom + 8 : r.top - 8, below });
  };
  return (
    <>
      <span
        ref={ref}
        className={className}
        tabIndex={cell ? -1 : 0}
        aria-describedby={id}
        onMouseEnter={show}
        onMouseLeave={() => setPos(null)}
        onFocus={show}
        onBlur={() => setPos(null)}
        onKeyDown={(e) => e.key === "Escape" && setPos(null)}
      >
        {children}
      </span>
      {/* The description lives outside the text (hidden still names it for aria-describedby), so a heading or a cell keeps its own name. */}
      {createPortal(
        <span id={id} hidden>
          {title}. {text}
        </span>,
        document.body,
      )}
      {pos &&
        createPortal(
          <div className="tip" role="tooltip" style={{ left: pos.x, top: pos.y, transform: pos.below ? undefined : "translateY(-100%)" }}>
            <b>{title}</b>
            {text}
          </div>,
          document.body,
        )}
    </>
  );
}

// A word with a plain explanation.
export function Term({ k, children }: { k: GlossaryKey; children?: ReactNode }) {
  const entry = GLOSSARY[k];
  if (!entry) return <>{children}</>;
  return (
    <Tip title={entry.title} text={entry.text} className="term">
      {children ?? entry.title}
    </Tip>
  );
}

// A value a model produced: the tooltip says which model and from what. `extra` adds a line for this value.
// cell: a value in a table cell. Hover still shows the source; the keyboard reaches it on the column header.
export function Src({ k, extra, children, cell }: { k: SourceKey; extra?: string; children: ReactNode; cell?: boolean }) {
  const entry = SOURCES[k];
  return (
    <Tip title={entry.title} text={extra ? `${entry.text} ${extra}` : entry.text} className="src" cell={cell}>
      {children}
    </Tip>
  );
}

// The wait for an answer. The shapes have the size of the content, and the note floats, so nothing moves.
export function Loading({ what, elapsed = 0, slowNote, frame }: { what: string; elapsed?: number; slowNote?: string; frame?: ReactNode }) {
  const slow = elapsed >= 5;
  return (
    <>
      <p className="sr-only" role="status" aria-busy="true">
        Loading {what}
        {slow && slowNote ? `. ${slowNote}` : "."}
      </p>
      {frame ?? <Bones />}
      {slow && (
        <p className="slow-note" aria-hidden="true">
          Loading {what}: {elapsed} s so far. {slowNote}
        </p>
      )}
    </>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="state" role="status">
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ detail, retry, status }: { detail: string; retry: () => void; status?: number }) {
  return (
    <div className="state error" role="alert">
      <h3>{status === 404 ? "Not in the data" : status === 422 ? "This is not possible" : "Could not load this"}</h3>
      <p>{detail}</p>
      {/* A 422 breaks a rule, so the same question gets the same answer. The detail says what to change. */}
      {status !== 422 && (
        <button className="btn small" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  );
}

// Draws loading, error and empty states for one resource, then the content.
export function Await<T>({
  r,
  what,
  slowNote,
  isEmpty,
  empty,
  frame,
  children,
}: {
  r: Resource<T>;
  what: string;
  slowNote?: string;
  isEmpty?: (d: T) => boolean;
  empty?: ReactNode;
  frame?: ReactNode; // the shape of the content, drawn while it loads
  children: (d: T) => ReactNode;
}) {
  if (r.status === "error") return <ErrorState detail={r.error?.detail ?? "Unknown error"} status={r.error?.status} retry={r.retry} />;
  if (r.data === null) return <Loading what={what} elapsed={r.elapsed} slowNote={slowNote} frame={frame} />;
  if (isEmpty?.(r.data)) return <>{empty ?? <Empty title={`No ${what}`} />}</>;
  return (
    <div aria-busy={r.status === "loading"} style={{ display: "contents" }}>
      {children(r.data)}
    </div>
  );
}

export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
  small,
}: {
  label: string;
  value: T;
  options: { value: T; label: ReactNode }[];
  onChange: (v: T) => void;
  small?: boolean;
}) {
  const name = useId();
  return (
    <div className={`seg${small ? " small" : ""}`} role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <label key={o.value}>
          <input type="radio" name={name} value={o.value} checked={value === o.value} onChange={() => onChange(o.value)} />
          <span>{o.label}</span>
        </label>
      ))}
    </div>
  );
}

export function StatusBadge({ status, availability, missed = 0 }: { status: string | null; availability: number; missed?: number }) {
  if (!status && availability === 0) return <span className="badge bad">Missed {missed === 10 ? "10+" : missed} games</span>;
  if (status === "Out") return <span className="badge bad">Out</span>;
  if (status && status !== "Available") return <span className={`badge ${availability < 0.5 ? "bad" : "warn"}`}>{status}</span>;
  return null;
}

// The result of a game in a list: a full chip for a win, an empty one for a loss.
export const WinLoss = ({ won, small = false }: { won: boolean; small?: boolean }) => <span className={`wl${won ? " won" : ""}${small ? " small" : ""}`}>{won ? "W" : "L"}</span>;

export function Bar({ value, max = 1, tone = "mint", label }: { value: number; max?: number; tone?: "mint" | "ball" | "dim"; label: string }) {
  const color = tone === "mint" ? "var(--mint)" : tone === "ball" ? "var(--ball)" : "var(--dim)";
  return (
    <span role="img" aria-label={label} style={{ display: "inline-block", width: 54, height: 6, borderRadius: 3, background: "var(--line)", verticalAlign: "middle" }}>
      <span style={{ display: "block", width: `${Math.max(0, Math.min(1, value / max)) * 100}%`, height: "100%", borderRadius: 3, background: color }} />
    </span>
  );
}

// Tabs with the WAI-ARIA pattern: one tab stop, arrow keys, Home and End move between tabs.
export function Tabs<T extends string>({ label, tabs, value, onChange, id }: { label: string; tabs: readonly (readonly [T, ReactNode])[]; value: T; onChange: (v: T) => void; id: string }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const move = (i: number) => {
    const n = tabs.length;
    const k = ((i % n) + n) % n;
    onChange(tabs[k]![0]);
    refs.current[k]?.focus();
  };
  const at = tabs.findIndex(([t]) => t === value);
  // On a phone the tabs scroll sideways: keep the open one in view.
  // The braces matter: scrollIntoView can return a promise, and React would call it as the cleanup.
  useEffect(() => {
    void refs.current[at]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [at]);
  return (
    <div
      className="tabs"
      role="tablist"
      aria-label={label}
      onKeyDown={(e) => {
        if (e.key === "ArrowRight") move(at + 1);
        else if (e.key === "ArrowLeft") move(at - 1);
        else if (e.key === "Home") move(0);
        else if (e.key === "End") move(tabs.length - 1);
        else return;
        e.preventDefault();
      }}
    >
      {tabs.map(([t, text], i) => (
        <button
          key={t}
          ref={(el) => {
            refs.current[i] = el;
          }}
          id={`${id}-tab-${t}`}
          role="tab"
          aria-selected={t === value}
          aria-controls={`${id}-panel`}
          tabIndex={t === value ? 0 : -1}
          onClick={() => onChange(t)}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

export function TabPanel({ id, value, children }: { id: string; value: string; children: ReactNode }) {
  return (
    <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-tab-${value}`} tabIndex={0}>
      {children}
    </div>
  );
}
