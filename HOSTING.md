# Hosting gratis di Oracle Cloud

Hasil akhirnya: aplikasi terbuka di `https://nama-kamu.duckdns.org` dan bisa dipakai
siapa saja tanpa login.

## 1. Buat server

1. Daftar di https://www.oracle.com/cloud/free/ dan pilih region terdekat. Region tidak
   bisa diganti lagi.
2. Buka **Compute > Instances > Create instance**:
   - Image: **Ubuntu 24.04**
   - Shape: **Ampere, VM.Standard.A1.Flex**, 2 OCPU dan RAM 12 GB
   - Boot volume: **100 GB**, karena image backend besar
   - SSH key: pilih **Generate a key pair**, lalu simpan private key-nya baik-baik
3. Pastikan ada tulisan **Always Free-eligible** sebelum membuat server.
4. Catat **Public IP address**-nya.

Kalau muncul "Out of capacity", server gratisnya sedang penuh. Coba lagi lain waktu.

## 2. Buka port website

Di halaman instance, buka **Subnet > Security List > Add Ingress Rules**. Isi source
`0.0.0.0/0`, protokol TCP, port tujuan `80,443`.

## 3. Buat alamat gratis

Masuk ke https://www.duckdns.org, buat satu subdomain, lalu isi IP-nya dengan Public IP
server.

## 4. Kirim kode dari komputermu

Jalankan di PowerShell. Ganti lokasi key dan `IP_SERVER`:

```powershell
cd D:\laragon\laragon\www\research-paper\bahan\kode-jadi
git -c core.autocrlf=false archive -o ..\..\kode.tar.gz HEAD
scp -i C:\lokasi\key-kamu.key ..\..\kode.tar.gz ubuntu@IP_SERVER:~
ssh -i C:\lokasi\key-kamu.key ubuntu@IP_SERVER
```

`git archive` hanya mengambil file yang ada di Git, jadi `.env` tidak ikut terkirim.

## 5. Nyalakan di server

```bash
# Pasang Docker dan buka port di firewall Ubuntu
curl -fsSL https://get.docker.com | sudo sh
sudo iptables -I INPUT 1 -p tcp -m multiport --dports 80,443 -j ACCEPT
sudo netfilter-persistent save

# Buka kodenya
mkdir -p app && tar -xzf kode.tar.gz -C app && cd app

# Buat pengaturan. Ganti nama-kamu dengan subdomain-mu
echo "DB_PASSWORD=$(openssl rand -hex 16)" > .env
echo "DOMAIN=nama-kamu.duckdns.org" >> .env
cp backend/.env.example backend/.env
nano backend/.env    # isi API key, simpan dengan Ctrl+O, keluar dengan Ctrl+X
chmod 600 .env backend/.env

# Nyalakan
sudo docker compose -f docker-compose.yml -f docker-compose.hosting.yml up -d --build
```

Build pertama lama, karena mengunduh beberapa GB. Setelah selesai, tunggu sekitar dua
menit, lalu buka alamatmu.

## Yang perlu diketahui

- **Pakai API key terpisah** untuk server, supaya bisa dicabut tanpa mengganggu yang di
  komputermu.
- **Batas pemakaian** per hari: 50 pertanyaan dan 10 upload per alamat IP, serta 200
  pertanyaan dan 50 upload untuk semua orang. Ubah lewat `MAX_...` di `backend/.env`,
  lalu jalankan lagi perintah terakhir di atas.
- **Paper dikirim ke penyedia AI** (Groq, OpenRouter, dan lainnya) saat ditanya. Beri
  tahu pengunjung supaya tidak meng-upload dokumen rahasia.
- **Paper pengunjung tidak terhapus otomatis.** Cek sisa disk dengan `df -h`.
- **Server yang sepi** bisa diambil kembali oleh Oracle. Simpan backup data penting.
- Melihat error: `sudo docker compose logs backend --tail 50`
