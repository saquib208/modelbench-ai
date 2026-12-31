import Link from "next/link";

import { buttonClassName, EmptyState, PageHeader } from "@/components/ui";

export default function NotFound() {
  return (
    <>
      <PageHeader
        title="Page not found"
        description="The page you requested does not exist or may have moved."
      />
      <EmptyState
        icon="search"
        title="We couldn't find that page"
        description="Use the navigation to return to a workspace area, or go back to the Overview."
        action={
          <Link href="/overview" className={buttonClassName()}>
            Back to Overview
          </Link>
        }
      />
    </>
  );
}
