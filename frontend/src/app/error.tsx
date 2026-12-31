"use client";

import Link from "next/link";
import { useEffect } from "react";

import {
  Button,
  buttonClassName,
  ErrorState,
  PageHeader,
} from "@/components/ui";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <>
      <PageHeader
        title="Something went wrong"
        description="An unexpected error interrupted this view."
      />
      <ErrorState
        description="The view could not be rendered. Try again, or return to the Overview to continue."
        action={
          <>
            <Button onClick={reset}>Try again</Button>
            <Link
              href="/overview"
              className={buttonClassName({ variant: "secondary" })}
            >
              Back to Overview
            </Link>
          </>
        }
      />
    </>
  );
}
