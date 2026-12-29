// FILE INI: kerangka yang membungkus semua halaman: font, judul tab, dan bahasa.
// Nama layout.tsx khusus di Next.js, jadi tidak boleh diganti.

// Metadata = tipe untuk judul dan deskripsi halaman.
import type { Metadata } from "next";
// next/font mengunduh font saat build, jadi pengunjung tidak perlu mengambilnya dari
// Google.
import { Schibsted_Grotesk } from "next/font/google";
import "./globals.css";

// const = variabel yang tidak bisa diisi ulang. variable = nama variabel CSS untuk font
// ini, yang dipakai di globals.css.
const schibsted = Schibsted_Grotesk({
  subsets: ["latin"],
  variable: "--font-schibsted",
});

// Muncul di tab browser dan di hasil pencarian.
export const metadata: Metadata = {
  title: "Research Paper Summarizer",
  description: "Tanya jawab dan ringkasan paper dengan bukti halaman",
};

// { children } = isi halaman yang akan dibungkus. LayoutProps dibuat otomatis oleh
// Next.js.
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // Di dalam JSX, tanda { } berarti "jalankan sebagai JavaScript".
    <html lang="id" className={schibsted.variable}>
      <body>{children}</body>
    </html>
  );
}
