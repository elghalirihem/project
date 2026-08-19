const { isDerja, isFrench, temporaryError } = require("../services/language");

describe("détection de langue pour les erreurs API", () => {
  test.each([
    ["شنوة الضمانات متاع تأمين السيارات؟"],
    ["chneya les garanties mta3 assurance auto?"],
    ["9addech prix assurance?"],
  ])("reconnaît la derja : %s", (message) => {
    expect(isDerja(message)).toBe(true);
    expect(temporaryError(message)).toMatch(/^سامحنا/);
  });

  test("distingue le français, l'arabe et l'anglais", () => {
    expect(isFrench("Quelle assurance proposez-vous ?")).toBe(true);
    expect(temporaryError("ما هي الضمانات؟")).toMatch(/^عذرًا/);
    expect(temporaryError("What coverage is included?")).toMatch(/^Sorry/);
  });
});
