import { useEffect, useRef } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/api";
import { useMe, useSessionActions } from "@/hooks/useSession";
import { LogoMark } from "@/components/ui/Logo";
import { Button } from "@/components/ui/Button";
import { Callout } from "@/components/ui/Callout";
import { Spinner } from "@/components/ui/Spinner";

function reason(e: Error): string {
  // 404: guest demo mode is switched off on this server.
  if (e instanceof ApiError && e.status === 404) return "The demo isn't available here.";
  return e.message;
}

/**
 * `/demo`: the link an external site points at. Starts a guest session and opens the workspace;
 * a visitor who is already signed in (or already a guest) just continues.
 */
export default function DemoPage() {
  const me = useMe();
  const { setUser } = useSessionActions();
  const navigate = useNavigate();
  const requested = useRef(false);

  const start = useMutation({
    mutationFn: api.startGuest,
    onSuccess: (r) => {
      setUser(r.user);
      navigate("/app", { replace: true });
    },
  });

  useEffect(() => {
    // Once only (StrictMode runs effects twice in development), and only without an existing session.
    if (me.isPending || me.isError || me.data || requested.current) return;
    requested.current = true;
    start.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [me.isPending, me.isError, me.data]);

  if (me.data) return <Navigate to="/app" replace />;

  const error = me.error ?? start.error;
  return (
    <div className="grid min-h-full place-items-center bg-bg px-4 py-12">
      <div className="flex w-full max-w-[360px] flex-col items-center text-center">
        <LogoMark className="h-10 w-10" />
        {error ? (
          <>
            <h1 className="mt-5 text-xl font-semibold tracking-tight">The demo can&apos;t start right now</h1>
            <Callout tone="danger" className="mt-5 w-full text-left">
              {reason(error)}
            </Callout>
            <Button variant="secondary" className="mt-4 w-full" onClick={() => navigate("/login", { replace: true })}>
              Go to sign in
            </Button>
          </>
        ) : (
          <>
            <h1 className="mt-5 text-xl font-semibold tracking-tight">Starting the demo…</h1>
            <Spinner className="mt-5 h-5 w-5 text-muted" />
          </>
        )}
      </div>
    </div>
  );
}
