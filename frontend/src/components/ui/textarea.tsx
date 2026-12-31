import { forwardRef, type ComponentProps } from "react";

import { cn } from "@/lib/cn";

import { fieldBaseClassName } from "./input";

export type TextareaProps = ComponentProps<"textarea">;

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  function Textarea({ className, rows = 3, ...props }, ref) {
    return (
      <textarea
        ref={ref}
        rows={rows}
        className={cn(fieldBaseClassName, "min-h-20 resize-y", className)}
        {...props}
      />
    );
  },
);
