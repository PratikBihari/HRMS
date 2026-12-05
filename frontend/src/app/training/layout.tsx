import { privatePageMetadata } from "@/lib/seo";

export const metadata = privatePageMetadata("Training & Development", "Training programs, employee enrollments, completion tracking, and certifications.");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
