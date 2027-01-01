"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const authChangeEvent = "project-intelligence-auth-change";

export function AuthControls() {
  const router = useRouter();
  const [role, setRole] = useState("");

  useEffect(() => {
    const syncRole = () => {
      const token = window.localStorage.getItem("access_token");
      setRole(
        token
          ? window.localStorage.getItem("user_role")?.toUpperCase() ?? ""
          : "",
      );
    };
    const scheduleSync = () => {
      void Promise.resolve().then(syncRole);
    };

    scheduleSync();
    window.addEventListener("storage", scheduleSync);
    window.addEventListener(authChangeEvent, scheduleSync);
    return () => {
      window.removeEventListener("storage", scheduleSync);
      window.removeEventListener(authChangeEvent, scheduleSync);
    };
  }, []);

  function signOut() {
    window.localStorage.removeItem("access_token");
    window.localStorage.removeItem("user_role");
    setRole("");
    window.dispatchEvent(new Event(authChangeEvent));
    router.replace("/");
  }

  if (!role) {
    return (
      <Link
        className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-cyan-800"
        href="/"
      >
        Sign in
      </Link>
    );
  }

  return (
    <div className="flex items-center gap-3">
      <span className="text-sm text-slate-600">
        Signed in as <strong className="text-slate-900">{role}</strong>
      </span>
      <button
        className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-rose-300 hover:text-rose-700"
        onClick={signOut}
        type="button"
      >
        Log out
      </button>
    </div>
  );
}
