# FILE INI: resep untuk membuat image backend.
# ISTILAH: image = paket berisi program dan semua kebutuhannya. Container = image yang
# sedang berjalan.

# FROM = mulai dari image yang sudah ada. slim = versi kecil.
FROM python:3.12-slim
# RUN = jalankan perintah saat image dibuat.
RUN pip install --no-cache-dir uv==0.14.0

# WORKDIR = pindah folder. Perintah berikutnya berjalan di sini.
WORKDIR /app
# ENV = environment variable. HF_HOME = tempat menyimpan model, sengaja di dalam volume
# supaya tidak diunduh ulang.
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 HF_HOME=/app/data/huggingface

# Dependency dulu, supaya tidak diunduh ulang setiap kali kode berubah
COPY pyproject.toml uv.lock .python-version ./
# --locked = versinya harus persis uv.lock. --no-dev = tanpa pytest dan ruff.
RUN uv sync --locked --no-dev

# COPY = salin dari komputermu ke dalam image.
COPY app ./app
# Buat user biasa. Lebih aman daripada menjalankan server sebagai root (admin).
RUN useradd --create-home appuser && mkdir -p data && chown appuser data
USER appuser

# Keterangan port yang dipakai. Pembukaan port sebenarnya diatur di docker-compose.yml.
EXPOSE 8000
# CMD = perintah saat container dinyalakan. 0.0.0.0 = terima koneksi dari luar
# container.
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
