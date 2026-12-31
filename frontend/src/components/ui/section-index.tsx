"use client";

import { useEffect, useState } from "react";

import { cn } from "@/lib/cn";

export interface SectionIndexItem {
  id: string;
  label: string;
}

export interface SectionIndexProps {
  items: SectionIndexItem[];
  label?: string;
  className?: string;
}

export function SectionIndex({
  items,
  label = "On this page",
  className,
}: SectionIndexProps) {
  const [activeId, setActiveId] = useState(items[0]?.id ?? "");

  useEffect(() => {
    if (typeof window === "undefined" || items.length === 0) return;
    let frame = 0;

    const update = () => {
      const threshold = 136;
      let current = items[0]?.id ?? "";
      for (const item of items) {
        const element = document.getElementById(item.id);
        if (element && element.getBoundingClientRect().top <= threshold) {
          current = item.id;
        }
      }
      setActiveId((previous) => (previous === current ? previous : current));
    };

    const schedule = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        frame = 0;
        update();
      });
    };

    update();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    return () => {
      if (frame) window.cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
    };
  }, [items]);

  return (
    <nav
      aria-label={label}
      className={cn(
        "scrollbar-subtle flex items-center gap-gutter-xs overflow-x-auto",
        className,
      )}
    >
      <span className="shrink-0 pr-1 font-label text-label-sm uppercase text-on-surface-variant">
        {label}
      </span>
      {items.map((item) => {
        const active = activeId === item.id;
        return (
          <a
            key={item.id}
            href={`#${item.id}`}
            aria-current={active ? "location" : undefined}
            className={cn(
              "shrink-0 rounded-full border px-gutter-sm py-1 font-label text-label-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface",
              active
                ? "border-primary bg-primary text-on-primary"
                : "border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:border-primary/40 hover:text-on-surface",
            )}
          >
            {item.label}
          </a>
        );
      })}
    </nav>
  );
}
