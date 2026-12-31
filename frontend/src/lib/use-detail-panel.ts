"use client";

import { useCallback, useRef } from "react";

/**
 * Tracks a detail/inspector panel so it can be scrolled into view when an item
 * is selected on narrow viewports, where the panel renders below the list.
 */
export function useDetailPanel<T extends HTMLElement = HTMLElement>() {
  const ref = useRef<T>(null);

  const reveal = useCallback(() => {
    if (typeof window === "undefined") return;
    if (!window.matchMedia("(max-width: 1279px)").matches) return;
    window.requestAnimationFrame(() => {
      ref.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }, []);

  return { ref, reveal };
}
