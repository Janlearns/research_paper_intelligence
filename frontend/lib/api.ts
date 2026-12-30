// FILE INI: satu-satunya tempat yang memanggil backend.
// KENAPA: kalau alamat atau bentuk datanya berubah, cukup ubah di sini.

// Bentuk data di file ini harus sama dengan model Pydantic di backend.

// Pakai localhost, bukan 127.0.0.1. Kalau beda dengan alamat frontend, browser
// menganggapnya website lain dan cookie pengunjung tidak terkirim.
// process.env = pengaturan dari file .env. Tanda ?? = kalau kosong, pakai nilai di
// kanannya.
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// export = boleh dipakai file lain. Tanda | di sini berarti "salah satu dari".
export type Paper = {
  id: string;
  title: string;
  filename: string;
  page_count: number;
  status: "processing" | "ready" | "failed";
};

export type Citation = {
  chunk_id: string;
  paper_id: string;
  paper_title: string;
  page: number;
  section: string;
  text: string;
};

export type Claim = { heading: string; text: string; citations: Citation[] };

export type Answer = {
  found: boolean;
  claims: Claim[];
  interpretation: string;
  model: string;
};

export type Session = { id: string; title: string; paper_ids: string[] };

// answer kosong (null) kalau pesannya dari pengguna.
export type Message = {
  id: number;
  role: "user" | "assistant";
  text: string;
  answer: Answer | null;
};

export type Summary = {
  // Tanda [] di belakang = daftar (array) dari bentuk itu.
  sections: { heading: string; claims: Claim[] }[];
  interpretation: string;
  model: string;
};

export type ModelInfo = { id: string; provider: string; available: boolean };

// extends = mewarisi. Kita tambahkan status, supaya 404 bisa dibedakan dari error lain.
export class ApiError extends Error {
  // constructor = jalan saat objek dibuat, sama seperti __init__ di Python.
  constructor(
    message: string,
    // readonly = otomatis disimpan jadi isi objek dan tidak bisa diubah.
    readonly status: number,
  ) {
    super(message);
  }
}

// <T> = tipe yang ditentukan pemanggil, misalnya request<Paper[]>. "init?" = boleh
// kosong.
// Promise<T> = hasilnya baru ada nanti, jadi harus ditunggu dengan await.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    // fetch = fungsi bawaan browser untuk mengirim request. `...${x}` = sisipkan nilai
    // ke teks.
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      // Ikut kirim cookie pengunjung, walaupun port backend-nya beda.
      credentials: "include",
    });
  } catch {
    throw new ApiError("Backend tidak bisa dihubungi. Servernya sudah nyala?", 0);
  }
  // ok = benar untuk status 200 sampai 299. Tanda ! berarti "bukan".
  if (!response.ok) {
    // Kalau jawabannya bukan JSON, anggap saja null.
    const body = await response.json().catch(() => null);
    // body?.detail = ambil detail, tapi jangan error kalau body-nya null.
    const detail = typeof body?.detail === "string" ? body.detail : "Terjadi kesalahan";
    throw new ApiError(detail, response.status);
  }
  // 204 tidak punya isi, jadi tidak ada JSON yang bisa dibaca.
  return response.status === 204 ? (undefined as T) : response.json();
}

// Jalan pintas untuk mengirim data JSON.
function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    // JSON.stringify = ubah objek menjadi teks JSON.
    body: JSON.stringify(body),
  });
}

// Kumpulan semua panggilan. Dipakai seperti ini: await api.papers().
export const api = {
  papers: () => request<Paper[]>("/papers"),
  uploadPaper: (file: File) => {
    // FormData = format khusus untuk mengirim file.
    const form = new FormData();
    form.append("file", file);
    return request<Paper>("/papers", { method: "POST", body: form });
  },
  deletePaper: (id: string) => request<void>(`/papers/${id}`, { method: "DELETE" }),
  // #page=5 di ujung alamat menyuruh pembaca PDF di browser membuka halaman 5.
  pdfUrl: (paperId: string, page: number) => `${API_URL}/papers/${paperId}/file#page=${page}`,

  models: () => request<ModelInfo[]>("/llm/models"),

  sessions: () => request<Session[]>("/sessions"),
  session: (id: string) => request<Session & { messages: Message[] }>(`/sessions/${id}`),
  createSession: (paperIds: string[]) => post<Session>("/sessions", { paper_ids: paperIds }),
  deleteSession: (id: string) => request<void>(`/sessions/${id}`, { method: "DELETE" }),
  ask: (sessionId: string, question: string, model: string) =>
    // "model || null" = kalau teksnya kosong, kirim null.
    post<Message>(`/sessions/${sessionId}/messages`, { question, model: model || null }),

  summary: (paperId: string) => request<Summary>(`/papers/${paperId}/summary`),
  createSummary: (paperId: string, model: string) =>
    post<Summary>(`/papers/${paperId}/summary`, { model: model || null }),
};

// unknown = tipenya belum diketahui. instanceof = apakah dibuat dari class itu.
export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Terjadi kesalahan";
}
