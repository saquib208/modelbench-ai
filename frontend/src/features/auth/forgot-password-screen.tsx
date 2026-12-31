import Link from "next/link";

import { BrandMark } from "@/components/layout/brand-mark";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";

export function ForgotPasswordScreen() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
      <Card className="w-full max-w-md" padding="lg">
        <CardHeader>
          <BrandMark />
          <CardTitle>Reset your password</CardTitle>
          <CardDescription>
            Password resets are handled by your workspace administrator. Email
            delivery is not configured in this deployment.
          </CardDescription>
        </CardHeader>
        <CardContent className="mt-gutter-lg">
          <ol className="flex list-decimal flex-col gap-gutter-sm pl-5 font-body text-body-md text-on-surface-variant">
            <li>Contact an administrator for this workspace.</li>
            <li>
              An administrator can reset your password from{" "}
              <span className="font-label text-on-surface">
                Settings → Users &amp; Roles → Reset password
              </span>.
            </li>
            <li>Sign in again with the temporary password they provide.</li>
          </ol>
          <p className="mt-gutter-md font-body text-body-sm text-on-surface-variant">
            If you are already signed in, you can change your own password from
            the account menu in the top-right corner.
          </p>
          <div className="mt-gutter-lg flex flex-wrap items-center gap-gutter-md">
            <Link
              href="/login"
              className="inline-flex items-center font-label text-label-md text-primary hover:underline"
            >
              Back to sign in
            </Link>
          </div>
        </CardContent>
      </Card>
    </main>
  );
}
