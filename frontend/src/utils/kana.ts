const KATAKANA = /[ァ-ヶ]/g;
const TO_HIRAGANA = 0x60;

const toHiragana = (text: string): string =>
  text.replace(KATAKANA, (kana) => String.fromCharCode(kana.charCodeAt(0) - TO_HIRAGANA));

/** Whether two readings are the same, in katakana or hiragana. */
export const sameReading = (a: string, b: string): boolean => toHiragana(a) === toHiragana(b);
