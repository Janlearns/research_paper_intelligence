# FILE INI: resep image frontend, terdiri dari dua tahap.
# KENAPA DUA TAHAP: tahap pertama butuh banyak alat untuk build. Tahap kedua hanya
# mengambil hasil jadinya, jadi image akhirnya jauh lebih kecil.

# Tahap 1, diberi nama "build".
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
# npm ci = pasang persis sesuai package-lock.json.
RUN npm ci
COPY . .
# NEXT_PUBLIC_ ditanam saat build, jadi harus ada di sini, bukan saat container jalan
# ARG = nilai yang bisa diganti saat image dibuat.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
RUN npm run build

# Tahap 2, mulai lagi dari image bersih.
FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000
# --from=build = ambil dari tahap 1. --chown = jadikan milik user "node".
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
# Jangan jalan sebagai root.
USER node
EXPOSE 3000
# server.js dibuat otomatis oleh output: "standalone" di next.config.ts.
CMD ["node", "server.js"]
