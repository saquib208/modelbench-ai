"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { useAuth } from "@/features/auth/auth-provider";

export function RequireAuth({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { ready, authMode, principal, intentionalLogout } = useAuth();

  useEffect(() => {
    if (!ready) return;
    if (authMode === "local" && !principal) {
      if (intentionalLogout) {
        router.replace("/login");
      } else {
        const nextPath = `${pathname}${window.location.search}`;
        router.replace(`/login?next=${encodeURIComponent(nextPath)}`);
      }
    }
  }, [ready, authMode, principal, intentionalLogout, pathname, router]);

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
        <p className="font-body text-body-md text-on-surface-variant">
          Checking session…
        </p>
      </div>
    );
  }

  if (authMode === "local" && !principal) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
        <p className="font-body text-body-md text-on-surface-variant">
          Redirecting to sign in…
        </p>
      </div>
    );
  }

  return <>{children}</>;
}
