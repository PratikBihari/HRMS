import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("HR Helpdesk", "Employee HR query ticketing with SLA tracking and resolution history.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
