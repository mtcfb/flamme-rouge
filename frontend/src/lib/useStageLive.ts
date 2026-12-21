import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

export type LiveState = "connecting" | "live" | "polling";

/**
 * Keeps a stage page fresh. The stream says only "stage N is now version v / status s"; the page
 * then refetches the numbered, cacheable reads. If the stream fails, it polls every 5 s instead,
 * and on every (re)connect it refetches first, so nothing missed while away stays missed.
 */
export function useStageLive(stageId: number | undefined): LiveState {
  const client = useQueryClient();
  const [state, setState] = useState<LiveState>("connecting");

  useEffect(() => {
    if (!stageId || typeof EventSource === "undefined") return;
    const refresh = () => {
      for (const key of ["stage", "standings", "changes", "edition", "editions"]) {
        void client.invalidateQueries({ queryKey: [key] });
      }
    };
    let poll: number | undefined;
    const source = new EventSource(`/api/v1/stages/${stageId}/live`);
    source.onopen = () => {
      window.clearInterval(poll);
      poll = undefined;
      setState("live");
      refresh();
    };
    source.addEventListener("stage.updated", refresh);
    source.onerror = () => {
      setState("polling");
      if (poll === undefined) poll = window.setInterval(refresh, 5000);
    };
    return () => {
      source.close();
      window.clearInterval(poll);
    };
  }, [client, stageId]);

  return state;
}
