"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function DemoPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/market-system");
  }, [router]);
  return null;
}
