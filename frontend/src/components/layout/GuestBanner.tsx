import { useMe } from "@/hooks/useSession";
import { Badge } from "../ui/Badge";

/** Shown to demo guests on every page: this is sample data, and how many questions remain. */
export function GuestBanner() {
  const guest = useMe().data?.guest;
  if (!guest) return null;
  const left = guest.questions_left;

  return (
    <div role="status" className="flex flex-wrap items-center justify-center gap-x-2 gap-y-1 border-b border-border bg-accent/8 px-4 py-2 text-center text-[12.5px]">
      <Badge tone="accent">Demo</Badge>
      {guest.daily_limit_reached ? (
        <span>The demo has reached its limit for today. Please try again tomorrow.</span>
      ) : left <= 0 ? (
        <span>
          You&apos;ve used all {guest.question_limit} demo questions. Thanks for trying Inquira!
        </span>
      ) : (
        <span>
          You&apos;re exploring sample data (a public e-commerce dataset).{" "}
          <strong className="font-semibold">
            {left} of {guest.question_limit} questions left
          </strong>
          .
        </span>
      )}
    </div>
  );
}
