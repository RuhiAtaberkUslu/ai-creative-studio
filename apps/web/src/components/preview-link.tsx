"use client";

import { useState } from "react";
import { PreviewDrawer } from "@/components/preview-drawer";

export function PreviewLink({
  designId,
  videoId,
  approvalId,
  approvalState,
  className,
  children,
}: {
  designId?: string;
  videoId?: string;
  approvalId?: string;
  approvalState?: string;
  className?: string;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className={className}>
        {children}
      </button>
      {open ? (
        <PreviewDrawer
          designId={designId}
          videoId={videoId}
          approvalId={approvalId}
          approvalState={approvalState}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </>
  );
}
