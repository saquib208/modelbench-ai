"use client";

import type { ComponentProps } from "react";

import { useAuth } from "@/features/auth/auth-provider";

import { Button } from "./button";

export interface PermissionButtonProps extends ComponentProps<typeof Button> {
  permission: string;
}

export function PermissionButton({
  permission,
  ...props
}: PermissionButtonProps) {
  const { can } = useAuth();
  if (!can(permission)) {
    return <Button {...props} disabled title={`Requires ${permission}`} />;
  }
  return <Button {...props} />;
}
