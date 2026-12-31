"use client";

import { useEffect, useState, type FormEvent } from "react";

import { Button, Dialog, FormField, Input, useToast } from "@/components/ui";
import { api } from "@/lib/api";

export interface ChangePasswordDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ChangePasswordDialog({ open, onOpenChange }: ChangePasswordDialogProps) {
  const { toast } = useToast();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) {
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setError(null);
      setBusy(false);
    }
  }, [open]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (newPassword.length < 12) {
      setError("New password must be at least 12 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.auth.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      onOpenChange(false);
      toast({
        title: "Password updated",
        description: "Other sessions for your account were signed out.",
        tone: "success",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Change password"
      description="Enter your current password and choose a new one of at least 12 characters."
      footer={
        <>
          <Button
            type="button"
            variant="ghost"
            onClick={() => onOpenChange(false)}
            disabled={busy}
          >
            Cancel
          </Button>
          <Button type="submit" form="change-password-form" disabled={busy}>
            {busy ? "Saving…" : "Update password"}
          </Button>
        </>
      }
    >
      <form
        id="change-password-form"
        onSubmit={handleSubmit}
        className="flex flex-col gap-gutter-md"
      >
        <FormField id="change-current-password" label="Current password" required>
          <Input
            id="change-current-password"
            type="password"
            autoComplete="current-password"
            value={currentPassword}
            onChange={(event) => setCurrentPassword(event.target.value)}
            required
            disabled={busy}
          />
        </FormField>
        <FormField
          id="change-new-password"
          label="New password"
          required
          hint="At least 12 characters."
        >
          <Input
            id="change-new-password"
            type="password"
            autoComplete="new-password"
            minLength={12}
            value={newPassword}
            onChange={(event) => setNewPassword(event.target.value)}
            required
            disabled={busy}
          />
        </FormField>
        <FormField id="change-confirm-password" label="Confirm new password" required>
          <Input
            id="change-confirm-password"
            type="password"
            autoComplete="new-password"
            minLength={12}
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
            required
            disabled={busy}
          />
        </FormField>
        {error ? (
          <p
            role="alert"
            className="rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container"
          >
            {error}
          </p>
        ) : null}
      </form>
    </Dialog>
  );
}
