const derjaArabicMarkers = [
  "شنوة", "شنيا", "شنيّة", "شني", "قداش", "علاش", "كيفاش", "وين", "توا",
  "برشة", "ياسر", "نحب", "عندي", "متاع", "باش", "موش", "تنجم",
];

const derjaArabiziMarkers = [
  "chneya", "chneia", "chnowa", "chnoua", "chniya", "chni", "kadech",
  "9adech", "9addech", "3lech", "alech", "kifech", "win", "tawa", "barsha",
  "barche", "yaser", "nheb", "n7eb", "3andi", "andi", "mta3", "mte3", "bch",
  "bech", "mech", "mouch", "tnajem", "tnejm",
];

function isDerja(message) {
  const normalized = message.toLowerCase();
  const words = normalized.match(/[a-z0-9'-]+/g) || [];
  return derjaArabicMarkers.some((marker) => normalized.includes(marker))
    || derjaArabiziMarkers.some((marker) => words.includes(marker));
}

function isFrench(message) {
  const normalized = message.toLowerCase();
  const words = normalized.match(/[a-zàâçéèêëîïôùûüÿœ'-]+/g) || [];
  const markers = [
    "bonjour", "salut", "comment", "pourquoi", "quel", "quelle", "quels",
    "quelles", "assurance", "garantie", "sinistre", "agence", "contrat",
    "est-ce", "merci", "je", "vous", "mon", "ma", "mes", "une", "des",
    "pour", "avec",
  ];
  return /[àâçéèêëîïôùûüÿœ]/.test(normalized) || markers.some((marker) => words.includes(marker));
}

function temporaryError(message) {
  if (isDerja(message)) return "سامحنا، صارت غلطة وقتية في الخدمة. عاود جرّب بعد شوية.";
  if (/[\u0600-\u06ff]/.test(message)) return "عذرًا، حدث خطأ مؤقت في الخدمة. يُرجى إعادة المحاولة بعد قليل.";
  if (isFrench(message)) return "Désolé, une erreur temporaire est survenue. Merci de réessayer dans quelques instants.";
  return "Sorry, a temporary service error occurred. Please try again shortly.";
}

module.exports = { isDerja, isFrench, temporaryError };
