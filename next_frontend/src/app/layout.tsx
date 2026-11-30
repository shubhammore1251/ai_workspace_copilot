import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/providers/theme-provider";
import { Toaster } from "@/components/ui/sonner";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim();
const metadataBase = siteUrl ? new URL(siteUrl) : undefined;

export const metadata: Metadata = {
  metadataBase,
  applicationName: "Support Copilot",
  title: {
    default: "Support Copilot | AI-Assisted Ticket Triage & Resolution",
    template: "%s | Support Copilot",
  },
  description:
    "Bring support tickets, customer context, company knowledge, and reviewed response drafts into one workflow. Support teams stay in control of every customer-facing action.",
  icons: {
    icon: "/favicon.ico",
    apple: "/apple-icon.png",
  },
  manifest: "/manifest.json",
  keywords: [
    "AI support ticket triage",
    "customer support workspace",
    "support ticket prioritization",
    "AI response drafts",
    "support knowledge base",
    "human-reviewed AI support",
    "support operations",
  ],
  category: "business",
  openGraph: {
    title: "Support Copilot | AI-Assisted Support Operations",
    description:
      "Triage incoming support requests, find relevant knowledge, and prepare context-aware response drafts for your team to review.",
    siteName: "Support Copilot",
    type: "website",
    locale: "en_US",
    url: siteUrl || undefined,
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "Support Copilot — AI-assisted support operations",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Support Copilot | AI-Assisted Support Operations",
    description:
      "A clearer workflow for support ticket triage, knowledge retrieval, and human-reviewed response drafts.",
    images: ["/og-image.png"],
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      "max-image-preview": "large",
      "max-snippet": -1,
      "max-video-preview": -1,
    },
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark" style={{ colorScheme: "dark" }} suppressHydrationWarning>
      <body
        className={`${geistSans.variable} ${geistMono.variable} min-h-screen font-sans antialiased`}
      >
        <ThemeProvider>
          {children}
          <Toaster position="top-right" richColors closeButton />
        </ThemeProvider>
      </body>
    </html>
  );
}
