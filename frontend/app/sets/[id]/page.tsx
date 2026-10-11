import { Suspense } from "react";
import { Spinner } from "@/components/ui";
import SetView from "./set-view";

export default function SetPage({ params }: PageProps<"/sets/[id]">) {
  return (
    <Suspense fallback={<Spinner label="불러오는 중…" />}>
      {params.then(({ id }) => <SetView id={id} />)}
    </Suspense>
  );
}
