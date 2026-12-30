-- Menambah kolom pemilik ke database yang dibuat sebelum ada guest session.
-- Jalankan satu kali. Database baru tidak perlu, karena tabelnya langsung lengkap.
-- Tidak ada baris yang dihapus. Data lama pemiliknya kosong, jadi tidak muncul di web.
ALTER TABLE papers
  ADD COLUMN owner_id VARCHAR(64) NOT NULL DEFAULT '' AFTER filename,
  DROP INDEX sha256,
  ADD UNIQUE INDEX owner_id (owner_id, sha256);
ALTER TABLE chat_sessions
  ADD COLUMN owner_id VARCHAR(64) NOT NULL DEFAULT '' AFTER id,
  ADD INDEX ix_chat_sessions_owner_id (owner_id);
