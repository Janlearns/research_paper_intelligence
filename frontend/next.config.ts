// FILE INI: pengaturan Next.js. Sebagian besar isinya dibuat otomatis oleh
// create-next-app.

// "import type" = hanya mengambil tipenya, hilang saat program dijalankan.
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Hasil build dikumpulkan di satu folder berisi yang perlu saja. Dibutuhkan Docker.
  output: "standalone",
  // Bawaan create-next-app: mengizinkan hasil komponen disimpan sementara (cache).
  cacheComponents: true,
  // Bawaan create-next-app: halaman yang ditautkan diambil sebagian lebih dulu.
  partialPrefetching: true,
  // Turbopack = alat yang menyatukan semua file jadi siap dibaca browser. Aturan di
  // bawah menyuruhnya memproses file CSS dengan Tailwind.
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

// export default = isi utama yang diberikan file ini ke file lain.
export default nextConfig;
