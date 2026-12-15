"use client";

import { IconScan, IconShield, IconBook } from "./Icons";

export type Tab = "setups" | "risk" | "journal";

export const TABS: { id: Tab; label: string; Icon: typeof IconScan }[] = [
  { id: "setups", label: "Setups", Icon: IconScan },
  { id: "risk", label: "Risk", Icon: IconShield },
  { id: "journal", label: "Journal", Icon: IconBook },
];

/** Floating Liquid Glass tab bar for iPhone / iPad, clear of the home indicator. */
export default function TabBar({ tab, onChange, badges }: { tab: Tab; onChange: (t: Tab) => void; badges?: Partial<Record<Tab, number>> }) {
  return (
    <nav
      className="fixed left-0 right-0 z-40 flex justify-center pointer-events-none"
      style={{ bottom: "max(12px, calc(var(--safe-bottom) - 6px))" }}
      aria-label="Sections"
    >
      <div className="glass rim pointer-events-auto flex gap-1" style={{ borderRadius: 999, padding: 5 }}>
        {TABS.map(({ id, label, Icon }) => {
          const active = id === tab;
          const badge = badges?.[id];
          return (
            <button
              key={id}
              onClick={() => onChange(id)}
              aria-current={active ? "page" : undefined}
              className="press relative flex flex-col items-center justify-center"
              style={{
                width: 84,
                height: 54,
                borderRadius: 999,
                gap: 2,
                color: active ? "var(--blue)" : "var(--text-secondary)",
                background: active ? "var(--glass-tint-active)" : "transparent",
                boxShadow: active ? "inset 0 1px 0 var(--glass-highlight)" : "none",
              }}
            >
              <Icon size={22} strokeWidth={active ? 2.2 : 1.9} />
              <span style={{ fontSize: 10.5, fontWeight: 600 }}>{label}</span>
              {!!badge && (
                <span
                  className="absolute num"
                  style={{
                    top: 5,
                    right: 18,
                    minWidth: 17,
                    height: 17,
                    padding: "0 4px",
                    borderRadius: 999,
                    background: "var(--red)",
                    color: "#fff",
                    fontSize: 10,
                    fontWeight: 700,
                    lineHeight: "17px",
                  }}
                >
                  {badge}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </nav>
  );
}
