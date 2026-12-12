// Where the real-time proof's call count comes from (research.live_check via brain._live_summary).
// The Brain page shows several 30-day counts (the scorecard table, the live forward test, this proof); this one leaves
// out calls the ranker itself ordered (their #1 wasn't the old way's, so there's nothing to compare) and calls where
// some idea hadn't stored the rule's input yet (a blank input would tie every idea: no real test). Older stored checks
// lack the breakdown: then we say nothing.

const INPUT_NAMES = { rskew: 'skew reading' };

const fmt = (n) => Number(n).toLocaleString('en-US');

export function liveCountNote(lv) {
  if (!lv || lv.graded == null || !(lv.graded > 0)) return '';
  const ranked = Number(lv.ranker_ordered || 0), missing = Number(lv.missing_inputs || 0);
  if (ranked + missing === 0) {
    return `That's every real-time call graded ${lv.days || 30} days on${asOf(lv)}.`;
  }
  const parts = [];
  if (ranked > 0) parts.push(`${fmt(ranked)} the ranker itself ordered (their #1 wasn't the old way's, so there's nothing to compare)`);
  if (missing > 0) {
    const names = (lv.need || []).map((k) => INPUT_NAMES[k]).filter(Boolean);
    const what = names.length === 1 ? `the ${names[0]} this rule ranks on` : "the input this rule ranks on";
    parts.push(`${fmt(missing)} where some idea doesn't have ${what} yet (it's filled in a few hundred a night)`);
  }
  return `That's ${fmt(lv.n)} of the ${fmt(lv.graded)} real-time calls graded ${lv.days || 30} days on${asOf(lv)}, leaving out ${parts.join(' and ')}.`;
}

function asOf(lv) {
  if (!lv.checked_at) return '';
  const d = new Date(lv.checked_at);
  if (Number.isNaN(d.getTime())) return '';
  return ` when it was last checked (${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })})`;
}
