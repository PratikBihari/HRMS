# YDM HRMS — UI Design System

Inspired by **Linear**, **Stripe Dashboard**, **Notion**, **Zoho People**, **BambooHR**, and **Rippling**.

## 1. Color Palette (Light & Dark Tokens)

| Token | Light Mode | Dark Mode | Usage |
|---|---|---|---|
| `--bg-canvas` | `#F8FAFC` | `#090D16` | Main application canvas |
| `--bg-surface` | `#FFFFFF` | `#111827` | Cards, panels, modals |
| `--bg-subtle` | `#F1F5F9` | `#1E293B` | Table headers, hover pills |
| `--border` | `#E2E8F0` | `#1F2937` | 1px crisp structural borders |
| `--text-primary` | `#0F172A` | `#F8FAFC` | Headings & primary labels |
| `--text-secondary` | `#475569` | `#94A3B8` | Metadata, captions |
| `--brand-primary` | `#4F46E5` (Indigo 600) | `#6366F1` (Indigo 500) | Primary actions, active nav |
| `--brand-accent` | `#0EA5E9` | `#38BDF8` | Charts, secondary highlights |
| `--success` | `#10B981` | `#34D399` | Present, Approved, Paid |
| `--warning` | `#F59E0B` | `#FBBF24` | Late, Pending, Expiring |
| `--danger` | `#EF4444` | `#F87171` | Absent, Rejected, SLA Breach |

## 2. Typography & Formatting

- **Font Stack:** `Plus Jakarta Sans` / `Inter` for UI, `JetBrains Mono` for employee codes, PAN/UAN masks, and financial tabular figures (`tabular-nums`).
- **Indian Currency Formatting:** `Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })` (`₹1,24,500.00`).
- **Timezone:** All timestamps formatted in `Asia/Kolkata` (IST).

## 3. Component Standards & Accessibility

- **Dialogs & Modals:** Built on native `<dialog>` (`showModal()`) with `overscroll-behavior: contain`, `Esc` dismissal, automatic focus restoration, and Framer Motion subtle entrance.
- **Responsive Tables:** Semantic `<table>` with `<thead>`, `<tbody>`, sticky headers, container queries (`@container`) stacking cleanly on mobile cards, keyboard-scrollable wrapper (`tabindex="0"`), search, filters, and pagination.
- **Mobile Navigation:** Collapsible desktop sidebar + accessible slide-over navigation drawer on `<1024px`.
- **States:** Every view implements skeleton loaders, actionable empty states, inline Zod validation errors, and toast feedback.
