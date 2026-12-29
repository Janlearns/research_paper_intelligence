# FILE INI: mengatur bentuk catatan (log) yang muncul di terminal.
# KENAPA BUKAN print(): log punya waktu, tingkat kepentingan, dan bisa disaring.

# logging: bawaan Python, jadi tidak perlu dipasang.
import logging


# Dipanggil satu kali saja dari main.py. "-> None" artinya tidak mengembalikan apa-apa.
def setup_logging(level: str) -> None:
    # basicConfig = pengaturan dasar yang berlaku untuk seluruh aplikasi.
    logging.basicConfig(
        # Catatan yang tingkatnya di bawah ini tidak ditampilkan.
        level=level,
        # asctime = waktu, levelname = tingkat, name = file asalnya, message = isi
        # pesannya.
        # %(...)s adalah tempat kosong yang nanti diisi teks.
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
