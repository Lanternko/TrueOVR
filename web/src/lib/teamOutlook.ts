import { usePreference } from "./navigation";

export const outlookLabels = { today: "即戰力", season: "季末預測" };
export type Outlook = keyof typeof outlookLabels;

export function useTeamOutlook() {
  const [stored, setStored] = usePreference("teamsView3", "today");
  const mode: Outlook = stored === "season" ? "season" : "today";
  function select(next: string) {
    if (next === "season" || next === "today") setStored(next);
  }
  return [mode, select] as const;
}
