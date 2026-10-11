import { Suspense } from "react";
import { Spinner } from "@/components/ui";
import DocumentView from "./document-view";

export default function DocumentPage({ params }: PageProps<"/documents/[id]">) {
  return (
    <Suspense fallback={<Spinner label="불러오는 중…" />}>
      {params.then(({ id }) => <DocumentView id={id} />)}
    </Suspense>
  );
}
