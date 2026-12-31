import { Injectable, computed, effect, signal } from '@angular/core';

const id = {
  skip: 'Langsung ke isi',
  navLabel: 'Menu utama',
  navMap: 'Peta',
  navRead: 'Cara baca',
  navSource: 'Sumber data',
  sendPost: 'Kirim postingan',
  otherLanguage: 'English',
  eyebrow: 'Sebelum sewa atau beli rumah',
  title1: 'Daerah ini',
  title2: 'banjir nggak?',
  lead: 'Ketik alamat, kelurahan, atau kota mana saja di Indonesia. Lihat riwayat banjirnya dan peluang banjir saat hujan.',
  searchLabel: 'Alamat, perumahan, kelurahan, atau kota',
  searchHint: 'Contoh: Jalan Jatinegara Barat',
  searchButton: 'Cek',
  clear: 'Hapus',
  try: 'Coba:',
  orMap: 'Atau klik daerah mana saja di peta.',
  searching: 'Mencari…',
  searchAddress: 'Cari alamat “{q}”',
  onlySimilar: 'Tidak ada yang sama persis. Ini tempat yang paling mirip.',
  noMatch: 'Alamat tidak ditemukan. Coba nama jalan tanpa nomor dan tambahkan nama kotanya.',
  addressDown:
    'Pencarian alamat sedang tidak bisa dipakai. Nama kelurahan dan kota tetap bisa dicari.',
  loadFailed: 'Data tidak bisa dimuat. Periksa koneksi, lalu coba lagi.',
  retry: 'Coba lagi',
  outside: 'Titik ini di luar daratan Indonesia.',
  back: 'Cari tempat lain',
  copyLink: 'Salin tautan',
  copied: 'Tautan disalin',
  NONE: 'Belum ada banjir tercatat',
  LOW: 'Riwayat banjir rendah',
  MEDIUM: 'Riwayat banjir sedang',
  HIGH: 'Riwayat banjir tinggi',
  eventsIn: 'kejadian banjir resmi di Kelurahan {name}, {from}–{to}',
  eventIn: 'kejadian banjir resmi di Kelurahan {name}, {from}–{to}',
  rank: 'Peringkat {rank} terbanyak dari {areas} kelurahan.',
  noneNote: 'BPBD tidak mencatat banjir di kelurahan ini. Itu bukan jaminan bebas banjir.',
  byYear: 'Kejadian per tahun',
  asTable: 'Lihat sebagai tabel',
  year: 'Tahun',
  events: 'Kejadian',
  eventsCount: '{n} kejadian',
  nearbyRadius: 'Dalam radius {m} m',
  nearbyArea: 'Laporan warga di kelurahan ini',
  floodDays: 'hari dengan laporan banjir',
  deepest: 'laporan terdalam',
  noDepth: 'Kedalaman tidak dilaporkan',
  evidence: 'Lihat buktinya',
  evidenceCount: 'Menampilkan {shown} dari {total}',
  noEvidence:
    'Belum ada laporan atau postingan di sekitar sini. Itu tidak berarti tidak pernah banjir.',
  openPost: 'Buka postingan',
  openPhoto: 'Buka foto',
  away: '{m} m dari sini',
  flag: 'Laporkan',
  flagged: 'Terima kasih, akan kami tinjau.',
  flagFailed: 'Gagal mengirim. Coba lagi nanti.',
  havePost: 'Punya postingan banjir di sini?',
  photoAlt: 'Foto laporan banjir, {date}',
  mapLabel: 'Peta riwayat banjir di Indonesia',
  allYears: 'Semua',
  period: 'Tahun pada peta',
  legend: 'Riwayat banjir',
  legendYear: 'Riwayat banjir, {year}',
  reportDot: 'Laporan warga',
  readTitle: 'Tiga hal sebelum percaya angkanya.',
  readLead: 'Riwayat membantu, tapi bukan ramalan.',
  read1Title: 'Jakarta lebih rinci',
  read1:
    'Di Jakarta, BPBD mencatat banjir per kelurahan. Di luar Jakarta, kami menghitung hari dengan berita banjir di seluruh kabupaten atau kota.',
  read2Title: 'Berita dan laporan tidak merata',
  read2:
    'Daerah ramai lebih sering diberitakan. Daerah terpencil bisa banjir tanpa tercatat di sini.',
  read3Title: 'Tanya tetangga',
  read3: 'Kosong bukan berarti aman. Tanyakan ke warga atau ketua RT, dan datang saat hujan deras.',
  cityTitle: '{n} catatan banjir',
  cityLead:
    '{news} banjir dari berita, {reports} laporan warga, dan {official} kejadian resmi BPBD. Satu banjir bisa tercatat lebih dari sekali.',
  sourceTitle: 'Dari mana datanya',
  source1: 'Kejadian resmi di Jakarta dari peta Open Data Kebencanaan BPBD DKI Jakarta.',
  source2: '{n} laporan warga dari PetaBencana.id (CC BY-NC 4.0), termasuk laporan Qlue dan Detik.',
  source3:
    'Model machine learning menyaring laporan PetaBencana yang tampaknya latihan atau uji coba. Laporan di hari dengan sedikit hujan juga dibuang. Model ini masih bisa salah.',
  source4: 'Postingan dari pengunjung diperiksa dulu dan tidak menambah hitungan banjir.',
  source6:
    'Nama perumahan dan tempat umum dari Overture Maps Foundation (CDLA Permissive 2.0 dan Apache 2.0).',
  source5:
    'Alamat yang Anda cari dikirim ke layanan pencarian OpenStreetMap (Nominatim dan Photon) untuk dicari lokasinya. Kami tidak menyimpannya di database.',
  updated: 'Data diperbarui {date}.',
  independent:
    'Situs ini tidak berafiliasi dengan BPBD, PetaBencana, Google, NASA, atau pemerintah.',
  formTitle: 'Kirim postingan banjir',
  formLead: 'Postingan tampil di sini setelah diperiksa.',
  formPlace: 'Tempat',
  formNoPlace: 'Cari atau klik tempat di peta dulu, lalu kirim postingannya.',
  formUrl: 'Tautan postingan',
  formUrlHint: 'Instagram, TikTok, X, Facebook, Threads, YouTube, atau media berita',
  formDate: 'Tanggal banjir',
  formSend: 'Kirim',
  formSending: 'Mengirim…',
  cancel: 'Batal',
  close: 'Tutup',
  formDone: 'Terkirim. Postingan akan tampil setelah diperiksa.',
  UNSUPPORTED_LINK: 'Pakai tautan https langsung ke postingan dari situs yang didukung.',
  INVALID_DATE: 'Pilih tanggal banjir, tidak boleh di masa depan.',
  OUTSIDE_INDONESIA: 'Titik ini di luar daratan Indonesia.',
  ALREADY_SENT: 'Postingan ini sudah pernah dikirim.',
  TOO_MANY_REQUESTS: 'Terlalu banyak permintaan. Coba lagi sebentar.',
  POSTS_CLOSED: 'Pengiriman postingan belum dibuka. Postingan Anda tidak tersimpan.',
  sendFailed: 'Gagal mengirim. Isian Anda masih ada, coba lagi.',
  newsDaysCount: '{n} hari dengan berita banjir',
  newsDaysIn: 'hari dengan berita banjir di {name}, {from}–{to}',
  newsDayIn: 'hari dengan berita banjir di {name}, {from}–{to}',
  perYear: 'Perkiraan: sekitar {n} per tahun. Tahun terbaru dihitung lebih besar.',
  perYearFew: 'Perkiraan: kurang dari 1 per tahun. Tahun terbaru dihitung lebih besar.',
  rankRegency: 'Peringkat {rank} terbanyak dari {areas} kabupaten dan kota.',
  noneNoteRegency: 'Kami tidak menemukan berita banjir di sini. Itu bukan jaminan bebas banjir.',
  byYearRegency: 'Hari dengan berita banjir per tahun',
  riskTitle: 'Kalau hujan, seberapa mungkin banjir?',
  riskLead:
    'Peluang ada berita banjir di mana pun di {place} pada hari itu, bukan peluang rumah ini kebanjiran.',
  riskRain: 'Hujan hari itu',
  riskChance: 'Peluang',
  riskDays: 'sekitar {n} hari per tahun',
  riskNote:
    'Perkiraan model dari hujan dan riwayat banjir. Jangan dipakai sebagai peringatan dini.',
  highTide: 'Kering, tapi pasang sangat tinggi',
  riskNoteTide:
    'Perkiraan model dari hujan, pasang laut, dan riwayat banjir. Jangan dipakai sebagai peringatan dini.',
  rain0: 'Kering atau gerimis',
  rain1: 'Hujan ringan, 5–20 mm',
  rain2: 'Hujan sedang, 20–50 mm',
  rain3: 'Hujan lebat, 50 mm ke atas',
  nearbyRegency: 'Banjir di kabupaten atau kota ini',
  newsDays: 'hari dengan berita banjir sejak 2017',
  newsTitle: 'Banjir terbaru di berita',
  newsNote:
    'Berita sering hanya menyebut nama kelurahan atau kecamatan, jadi titik pastinya bisa lebih jauh.',
  findNews: 'Cari beritanya',
  shortNONE: 'Tidak ada',
  shortLOW: 'Rendah',
  shortMEDIUM: 'Sedang',
  shortHIGH: 'Tinggi',
  cityChart: 'Kejadian resmi di Jakarta per tahun',
  sourceNews:
    '{n} banjir dari berita, dikumpulkan Google dengan AI (CC BY 4.0). Datanya sampai {date} dan tidak diperbarui tiap minggu. Lokasi atau tanggalnya bisa keliru.',
  sourceRisk:
    'Peluang banjir dihitung model kami dari hujan satelit NASA (IMERG), pasang laut (Open-Meteo dan Copernicus Marine), dan riwayat banjir di berita.',
  sourceBorders: 'Batas wilayah dari BPS dan OCHA (CC BY 3.0 IGO), disederhanakan, lewat',
};

const en: Record<keyof typeof id, string> = {
  skip: 'Skip to content',
  navLabel: 'Main menu',
  navMap: 'Map',
  navRead: 'How to read it',
  navSource: 'Data sources',
  sendPost: 'Send a post',
  otherLanguage: 'Indonesia',
  eyebrow: 'Before you rent or buy a home',
  title1: 'Does this',
  title2: 'place flood?',
  lead: 'Type any address, kelurahan or city in Indonesia. See its flood history and the chance of a flood when it rains.',
  searchLabel: 'Address, housing estate, kelurahan or city',
  searchHint: 'Example: Jalan Jatinegara Barat',
  searchButton: 'Check',
  clear: 'Clear',
  try: 'Try:',
  orMap: 'Or click any area on the map.',
  searching: 'Searching…',
  searchAddress: 'Search for the address “{q}”',
  onlySimilar: 'No exact match. These places are the most similar.',
  noMatch: 'No such address. Try the street without a number, and add the city.',
  addressDown: 'Address search is not available right now. Kelurahan and city names still work.',
  loadFailed: 'The data could not load. Check your connection and try again.',
  retry: 'Try again',
  outside: 'This spot is outside Indonesia.',
  back: 'Search another place',
  copyLink: 'Copy link',
  copied: 'Link copied',
  NONE: 'No flood on record',
  LOW: 'Low flood history',
  MEDIUM: 'Medium flood history',
  HIGH: 'High flood history',
  eventsIn: 'official flood events in Kelurahan {name}, {from}–{to}',
  eventIn: 'official flood event in Kelurahan {name}, {from}–{to}',
  rank: 'Number {rank} of {areas} kelurahan, most floods first.',
  noneNote:
    'BPBD has no flood on record for this kelurahan. That is not a promise that it never floods.',
  byYear: 'Events by year',
  asTable: 'View as a table',
  year: 'Year',
  events: 'Events',
  eventsCount: '{n} events',
  nearbyRadius: 'Within {m} m',
  nearbyArea: 'Resident reports in this kelurahan',
  floodDays: 'days with a flood report',
  deepest: 'deepest report',
  noDepth: 'Depth not reported',
  evidence: 'See the evidence',
  evidenceCount: 'Showing {shown} of {total}',
  noEvidence: 'No reports or posts near here yet. That does not mean it never floods.',
  openPost: 'Open post',
  openPhoto: 'Open photo',
  away: '{m} m away',
  flag: 'Report a problem',
  flagged: 'Thank you. We will review it.',
  flagFailed: 'That did not send. Try again later.',
  havePost: 'Have a post about a flood here?',
  photoAlt: 'Photo from a flood report, {date}',
  mapLabel: 'Map of flood history in Indonesia',
  allYears: 'All',
  period: 'Year shown on the map',
  legend: 'Flood history',
  legendYear: 'Flood history, {year}',
  reportDot: 'Resident report',
  readTitle: 'Three things before you trust the number.',
  readLead: 'History helps, but it is not a forecast.',
  read1Title: 'Jakarta has more detail',
  read1:
    'In Jakarta, BPBD records floods by kelurahan. Elsewhere we count days with flood news anywhere in the regency or city.',
  read2Title: 'News and reports are uneven',
  read2: 'Busy areas make the news more often. Remote places can flood without appearing here.',
  read3Title: 'Ask the neighbours',
  read3:
    'Empty does not mean safe. Ask residents or the head of the RT, and visit during heavy rain.',
  cityTitle: '{n} flood records',
  cityLead:
    '{news} floods from the news, {reports} resident reports and {official} official BPBD events. One flood can be recorded more than once.',
  sourceTitle: 'Where the data comes from',
  source1:
    'Official events in Jakarta come from the Open Data Kebencanaan map by BPBD DKI Jakarta.',
  source2:
    '{n} resident reports come from PetaBencana.id (CC BY-NC 4.0), including Qlue and Detik reports.',
  source3:
    'A machine learning model removes PetaBencana reports that look like drills or tests. Reports from days with little rain are left out too. The model can still be wrong.',
  source4: 'Posts from visitors are checked first and never add to the flood count.',
  source6:
    'Names of housing estates and landmarks come from the Overture Maps Foundation (CDLA Permissive 2.0 and Apache 2.0).',
  source5:
    'The address you search for is sent to OpenStreetMap search services (Nominatim and Photon) to find its location. We do not save it to our database.',
  updated: 'Data updated {date}.',
  independent:
    'This site is not affiliated with BPBD, PetaBencana, Google, NASA or any government.',
  formTitle: 'Send a flood post',
  formLead: 'It appears here after a check.',
  formPlace: 'Place',
  formNoPlace: 'Search for a place or click the map first, then send the post.',
  formUrl: 'Link to the post',
  formUrlHint: 'Instagram, TikTok, X, Facebook, Threads, YouTube or a news site',
  formDate: 'Date of the flood',
  formSend: 'Send',
  formSending: 'Sending…',
  cancel: 'Cancel',
  close: 'Close',
  formDone: 'Sent. It will appear after a check.',
  UNSUPPORTED_LINK: 'Use an https link straight to the post, from one of the supported sites.',
  INVALID_DATE: 'Choose the date of the flood. It cannot be in the future.',
  OUTSIDE_INDONESIA: 'This spot is outside Indonesia.',
  ALREADY_SENT: 'This post has already been sent.',
  TOO_MANY_REQUESTS: 'Too many requests. Try again in a moment.',
  POSTS_CLOSED: 'Sending posts is not open yet. Your post was not saved.',
  sendFailed: 'That did not send. Your entries are still here, so try again.',
  newsDaysCount: '{n} days with flood news',
  newsDaysIn: 'days with flood news in {name}, {from}–{to}',
  newsDayIn: 'day with flood news in {name}, {from}–{to}',
  perYear: 'Estimate: about {n} a year. Recent years count more.',
  perYearFew: 'Estimate: fewer than 1 a year. Recent years count more.',
  rankRegency: 'Number {rank} of {areas} regencies and cities, most floods first.',
  noneNoteRegency: 'We found no flood news here. That is not a promise that it never floods.',
  byYearRegency: 'Days with flood news by year',
  riskTitle: 'When it rains, how likely is a flood?',
  riskLead:
    'The chance of flood news from anywhere in {place} that day, not the chance that this home floods.',
  riskRain: 'Rain that day',
  riskChance: 'Chance',
  riskDays: 'about {n} days a year',
  riskNote: 'A model estimate from rain and flood history. Do not use it as an early warning.',
  highTide: 'Dry, but a very high tide',
  riskNoteTide:
    'A model estimate from rain, the tide and flood history. Do not use it as an early warning.',
  rain0: 'Dry or a drizzle',
  rain1: 'Light rain, 5–20 mm',
  rain2: 'Moderate rain, 20–50 mm',
  rain3: 'Heavy rain, 50 mm or more',
  nearbyRegency: 'Floods in this regency or city',
  newsDays: 'days with flood news since 2017',
  newsTitle: 'Latest floods in the news',
  newsNote:
    'Articles often name only a kelurahan or district, so the exact spot may be farther away.',
  findNews: 'Search the news',
  shortNONE: 'None',
  shortLOW: 'Low',
  shortMEDIUM: 'Medium',
  shortHIGH: 'High',
  cityChart: 'Official events in Jakarta by year',
  sourceNews:
    '{n} floods from the news, collected by Google with AI (CC BY 4.0). The data runs to {date} and is not updated weekly. Places or dates can be wrong.',
  sourceRisk:
    'The flood chance comes from our model, using NASA satellite rain (IMERG), sea tides (Open-Meteo and Copernicus Marine) and floods in the news.',
  sourceBorders: 'Borders from BPS and OCHA (CC BY 3.0 IGO), simplified, through',
};

export type Key = keyof typeof id;
type Language = 'id' | 'en';
const STORE = 'banjir-language';

@Injectable({ providedIn: 'root' })
export class I18n {
  readonly language = signal<Language>(this.initial());
  private readonly words = computed(() => (this.language() === 'id' ? id : en));
  private readonly locale = computed(() => (this.language() === 'id' ? 'id-ID' : 'en-GB'));

  constructor() {
    effect(() => {
      document.documentElement.lang = this.language();
      document.title =
        this.language() === 'id'
          ? 'Banjir nggak? Riwayat banjir di Indonesia'
          : 'Banjir nggak? Flood history in Indonesia';
    });
  }

  t(key: Key, values: Record<string, string | number> = {}): string {
    return this.words()[key].replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? ''));
  }

  number(value: number): string {
    return value.toLocaleString(this.locale());
  }

  date(value: string): string {
    return new Date(`${value}T00:00:00`).toLocaleDateString(this.locale(), {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  }

  toggle(): void {
    this.language.update((l) => (l === 'id' ? 'en' : 'id'));
    try {
      localStorage.setItem(STORE, this.language());
    } catch {
      // Private windows may refuse storage. The choice still works for this visit.
    }
  }

  private initial(): Language {
    let saved: string | null = null;
    try {
      saved = localStorage.getItem(STORE);
    } catch {
      // Same as above.
    }
    if (saved === 'id' || saved === 'en') {
      return saved;
    }
    return navigator.language.toLowerCase().startsWith('en') ? 'en' : 'id';
  }
}
