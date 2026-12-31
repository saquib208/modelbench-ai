"use client";

import { BrandMark } from "@/components/layout/brand-mark";
import { Card, CardContent } from "@/components/ui";

import { DemoAccessCard } from "./demo-access-card";
import { RequestAccessPanel } from "./request-access-panel";

export function RequestAccessScreen() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
      <div className="flex w-full max-w-5xl flex-col gap-gutter-lg">
        <BrandMark />
        <h1 className="sr-only">Request access to ModelBench AI</h1>
        <div className="grid items-start gap-gutter-xl lg:grid-cols-[minmax(0,1fr)_340px]">
          <Card padding="lg" className="order-2 lg:order-1">
            <CardContent>
              <RequestAccessPanel showDemo={false} />
            </CardContent>
          </Card>
          <DemoAccessCard
            variant="preview"
            className="order-1 lg:order-2 lg:sticky lg:top-6"
          />
        </div>
      </div>
    </main>
  );
}
