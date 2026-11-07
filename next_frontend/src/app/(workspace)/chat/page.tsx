import { redirect } from "next/navigation";

// Global Chat is retained under src/legacy/global-chat for future reuse.
// Ticket Intelligence is the supported conversational experience.
export default function LegacyChatRedirect() {
  redirect("/inbox");
}