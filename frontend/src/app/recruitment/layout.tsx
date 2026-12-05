import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Recruitment & ATS", "Manage job requisitions, candidate pipeline, interviews, and job offers.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
