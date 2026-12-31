"use client";

import {
  createContext,
  useContext,
  useId,
  useState,
  type ComponentProps,
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
} from "react";

import { cn } from "@/lib/cn";

export type TabsVariant = "pill" | "underline";

interface TabsContextValue {
  value: string;
  select: (value: string) => void;
  baseId: string;
  variant: TabsVariant;
}

const TabsContext = createContext<TabsContextValue | null>(null);

function useTabsContext(): TabsContextValue {
  const context = useContext(TabsContext);

  if (!context) {
    throw new Error("Tabs components must be rendered inside <Tabs>.");
  }

  return context;
}

function safeIdPart(value: string): string {
  return value.replace(/[^a-zA-Z0-9_-]/g, "-");
}

export interface TabsProps {
  defaultValue?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  variant?: TabsVariant;
  className?: string;
  children: ReactNode;
}

export function Tabs({
  defaultValue = "",
  value,
  onValueChange,
  variant = "pill",
  className,
  children,
}: TabsProps) {
  const [internalValue, setInternalValue] = useState(defaultValue);
  const currentValue = value ?? internalValue;
  const baseId = useId();

  const select = (nextValue: string) => {
    if (value === undefined) {
      setInternalValue(nextValue);
    }
    onValueChange?.(nextValue);
  };

  return (
    <TabsContext.Provider value={{ value: currentValue, select, baseId, variant }}>
      <div className={className}>{children}</div>
    </TabsContext.Provider>
  );
}

export function TabList({
  className,
  onKeyDown,
  ...props
}: ComponentProps<"div">) {
  const { variant } = useTabsContext();

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    onKeyDown?.(event);
    if (event.defaultPrevented) {
      return;
    }

    const tabs = Array.from(
      event.currentTarget.querySelectorAll<HTMLButtonElement>(
        '[role="tab"]:not([disabled])',
      ),
    );

    if (tabs.length === 0) {
      return;
    }

    const activeIndex = tabs.indexOf(
      document.activeElement as HTMLButtonElement,
    );
    let nextIndex: number | null = null;

    switch (event.key) {
      case "ArrowRight":
        nextIndex = activeIndex < 0 ? 0 : (activeIndex + 1) % tabs.length;
        break;
      case "ArrowLeft":
        nextIndex =
          activeIndex < 0
            ? tabs.length - 1
            : (activeIndex - 1 + tabs.length) % tabs.length;
        break;
      case "Home":
        nextIndex = 0;
        break;
      case "End":
        nextIndex = tabs.length - 1;
        break;
      default:
        return;
    }

    event.preventDefault();
    tabs[nextIndex]?.focus();
    tabs[nextIndex]?.click();
  };

  return (
    <div
      role="tablist"
      aria-orientation="horizontal"
      className={cn(
        "flex flex-wrap items-center",
        variant === "underline"
          ? "gap-gutter-sm border-b border-outline-variant"
          : "gap-gutter-sm",
        className,
      )}
      onKeyDown={handleKeyDown}
      {...props}
    />
  );
}

export interface TabProps extends Omit<ComponentProps<"button">, "value"> {
  value: string;
}

export function Tab({
  value,
  className,
  children,
  disabled = false,
  onClick,
  ...props
}: TabProps) {
  const context = useTabsContext();
  const selected = context.value === value;
  const idPart = safeIdPart(value);

  const handleClick = (event: MouseEvent<HTMLButtonElement>) => {
    onClick?.(event);
    if (!event.defaultPrevented) {
      context.select(value);
    }
  };

  const sharedClassName =
    "font-label text-label-md transition-colors duration-state-change ease-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:pointer-events-none disabled:opacity-50";

  const variantClassName =
    context.variant === "underline"
      ? cn(
          "-mb-px border-b-2 px-gutter-md py-gutter-sm",
          selected
            ? "border-primary text-primary"
            : "border-transparent text-on-surface-variant hover:border-outline-variant hover:text-on-surface",
        )
      : cn(
          "inline-flex items-center justify-center rounded-full border px-gutter-md py-gutter-xs",
          selected
            ? "border-primary bg-primary text-on-primary"
            : "border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface",
        );

  return (
    <button
      {...props}
      type="button"
      role="tab"
      id={`${context.baseId}-tab-${idPart}`}
      aria-controls={`${context.baseId}-panel-${idPart}`}
      aria-selected={selected}
      tabIndex={selected ? 0 : -1}
      disabled={disabled}
      onClick={handleClick}
      className={cn(sharedClassName, variantClassName, className)}
    >
      {children}
    </button>
  );
}

export interface TabPanelProps extends ComponentProps<"div"> {
  value: string;
}

export function TabPanel({
  value,
  className,
  children,
  ...props
}: TabPanelProps) {
  const context = useTabsContext();
  const selected = context.value === value;
  const idPart = safeIdPart(value);

  return (
    <div
      {...props}
      role="tabpanel"
      id={`${context.baseId}-panel-${idPart}`}
      aria-labelledby={`${context.baseId}-tab-${idPart}`}
      hidden={!selected}
      tabIndex={0}
      className={cn("focus-visible:outline-none", className)}
    >
      {children}
    </div>
  );
}
