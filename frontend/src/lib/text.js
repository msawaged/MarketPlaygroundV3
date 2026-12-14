const ACRONYMS = new Set(['ai', 'ev', 'evs', 'us', 'uk', 'eu', 'etf', 'etfs', 'reit', 'reits', 'gpu', 'gpus', 'fed', 'glp-1']);

/** "ai chips" -> "AI chips" */
export function themeLabel(t) {
  const words = String(t || '').split(' ').map((w) => (ACRONYMS.has(w.toLowerCase()) ? w.toUpperCase() : w));
  const s = words.join(' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}

// ---- "I doubt it": a news hunch's opposite, written the way a person would say it ----
// Mirrors backend seeder._lower_first / _negatable so the app and the brain phrase the other side the same way.
const PROPER = new Set(['iran', 'israel', 'china', 'canada', 'mexico', 'europe', 'japan', 'russia', 'ukraine', 'india',
  'brazil', 'taiwan', 'korea', 'germany', 'britain', 'france', 'italy', 'venezuela', 'gaza', 'gulf', 'saudi', 'english',
  'fed', 'congress', 'senate', 'democrats', 'republicans', 'democratic', 'republican', 'trump', 'musk', 'washington',
  'wall', 'medicare', 'medicaid', 'opec', 'hormuz', 'microsoft', 'apple', 'tesla', 'nvidia', 'amazon', 'google',
  'alphabet', 'meta', 'intel', 'oracle', 'boeing', 'netflix', 'walmart', 'palantir', 'anthropic', 'openai',
  // Nationalities and places the -ian / -ese rule misses; same list as backend seeder._PROPER.
  'american', 'african', 'asian', 'european', 'korean', 'chilean', 'mexican', 'british', 'spanish', 'irish',
  'danish', 'swedish', 'finnish', 'turkish', 'scottish', 'french', 'german', 'dutch', 'swiss', 'greek', 'thai',
  'israeli', 'argentine', 'texas', 'california', 'florida',
  'venezuelan', 'cuban', 'kenyan', 'moroccan', 'filipino', 'pakistani', 'iraqi', 'qatari', 'kuwaiti', 'emirati',
  'omani', 'yemeni', 'nepali', 'bangladeshi']);
const NEGATED = /\b(not|no|never|won't|can't|cannot|don't|doesn't|isn't|aren't|wasn't|weren't|shouldn't|wouldn't)\b|n['’]t\b/i;

// A plain describing word in front of a name ("Weaker North American car demand", "Stricter Indian tariffs",
// "Proposed Medicare rules"): its capital is only the sentence's. Same rule as backend seeder._modifies_name (which
// also reads the story's text for names like "Toyota"); "North American", "New York", "New Mexico", "Golden Dome",
// "Advanced Micro" stay names.
const MODIFIER_WORDS = new Set(['big', 'strong', 'weak', 'new', 'custom', 'wealthy', 'rich', 'poor', 'cheap', 'small',
  'more', 'fewer', 'less', 'many', 'most', 'few', 'top', 'key', 'major', 'global', 'high', 'low', 'slow', 'fast', 'soft',
  'hard', 'firm', 'steady', 'solid', 'heavy', 'record', 'fresh', 'extra', 'several', 'some', 'all']);
const REGION_START = new Set(['north', 'south', 'east', 'west', 'latin', 'central']);
function modifiesName(first, second) {
  const f = first.toLowerCase();
  const s = second.replace(/['’]s$/, '').toLowerCase();
  if (REGION_START.has(f) || !(MODIFIER_WORDS.has(f) || /^\w{2,}(er|est|ing|ed)$/i.test(f))) return false;
  const nationality = (PROPER.has(s) || PROPER.has(s.replace(/s+$/, ''))) && /(an|ish|ch|ss|ek|ai|li|ne|ese)s?$/.test(s);
  if (nationality || /(ian|ese)s?$/.test(s)) return true;
  if (f === 'new') return false;
  return PROPER.has(s) || REGION_START.has(s);
}

/** Lower-case the first letter so it reads after "I don't think", unless the first word is a name or acronym
 *  ("AI firms", "Nvidia", "China's", "Social Security", "5G" stay as they are). */
export function lowerFirst(s) {
  const text = String(s || '');
  const words = text.split(/\s+/);
  const w = words[0] || '';
  const core = w.replace(/[^\w'’-]/g, '');
  const bare = core.replace(/['’]s$/, '');
  if (['a', 'an', 'the'].includes(bare.toLowerCase())) return text.charAt(0).toLowerCase() + text.slice(1);
  const second = (words[1] || '').replace(/[^\w'’-]/g, '');
  // A capitalised second word makes a two-word name ("Hong Kong"), unless it's an acronym ("Cheaper AI chips").
  if (/[A-Z0-9]/.test(core.slice(1)) || bare !== core
      || (/^[A-Z]/.test(second) && !/^[A-Z0-9]{2}/.test(second) && !modifiesName(bare, second))
      || PROPER.has(bare.toLowerCase()) || /(ian|ese)$/.test(bare)
      || (/n$/i.test(bare) && PROPER.has(bare.toLowerCase().slice(0, -1)))) return text; // Venezuelan, Korean
  return text.charAt(0).toLowerCase() + text.slice(1);
}

/** The other side of a hunch: "Bitcoin may slide" -> "I don't think Bitcoin will slide";
 *  "AI firms will pay" -> "I don't think AI firms will pay"; an already negative hunch ("X won't ...") becomes
 *  "I doubt that X won't ..." instead of a double "don't ... won't". */
export function oppositeOf(hunch) {
  const h = String(hunch || '').trim().replace(/[.!]+$/, '');
  if (!h) return '';
  if (NEGATED.test(h)) return `I doubt that ${lowerFirst(h)}`;
  return `I don't think ${lowerFirst(h).replace(/\b(may|might|could)\b/, 'will')}`;
}

// Listing names as the exchange files them -> the company's name. "Coinbase Global, Inc. Class A Common Stock" ->
// "Coinbase Global, Inc." (bare: "Coinbase Global", for a sentence). Fund names ("SPDR S&P 500 ETF Trust") are untouched.
export function shortName(name, bare = false) {
  const n = String(name || '')
    .replace(/\s+((New\s+)?Common (Stock|Shares)|Capital Stock|Ordinary Shares|Class [A-C]\b.*|American Depositary.*)$/i, '')
    .trim();
  return bare ? n.replace(/,?\s+(Inc\.?|Corp\.?|Corporation|Co\.?|Ltd\.?|plc|Holdings?|Company)$/i, '').trim() : n;
}
