export type ClassValue = string | false | null | undefined;

/**
 * Join conditional class names. This intentionally stays dependency-free until
 * a conflict-aware merge utility is actually needed.
 */
export function cn(...classes: ClassValue[]): string {
  return classes.filter(Boolean).join(" ");
}
