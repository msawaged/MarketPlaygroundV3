// How to label the brain's Close Call lean beside the market's odds, from its own graded record (/v4/yesno/scorecard).
// The starting rules used to read "untested" on every question even after 100+ graded answers said they had done
// worse than the market's odds alone (live Dec 3: Brier 0.239 vs 0.227 over 9 closing days, past 2 errors). The
// label and the note now say what the record says. `model` is quote.brain_model; `score` the scorecard (or null).

export function leanText(model, score) {
  if (model === 'learned') {
    return {
      label: "Brain's lean (learned)",
      note: "This lean went live only after beating the market's odds on graded questions it hadn't seen. Every answer is graded.",
    };
  }
  const n = Number(score?.graded || 0);
  const days = Number(score?.days || 0);
  const v = n ? score.verdict : null;
  const on = `on ${n.toLocaleString('en-US')} graded question${n === 1 ? '' : 's'}${days > 1 ? ` closing on ${days} days` : ''}`;
  const brier = score?.brier_brain != null && score?.brier_market != null
    ? ` (Brier ${score.brier_brain} vs the market's ${score.brier_market}; lower is better)` : '';
  const split = score?.disagree?.n > 0
    ? ` Where it took the other side from the market, it was right ${score.disagree.right} of ${score.disagree.n}.` : '';
  const rules = 'Fixed starting rules (the trend and the app\'s stock ideas) move the market\'s odds a few points at most.';
  if (v === 'worse') {
    return {
      label: "Brain's lean (starting rules, has trailed the market)",
      note: `${rules} So far they have done worse than the market's odds alone: ${on}, the market's odds were closer to what happened, by more than luck would explain${brier}.${split} Read the market's odds as the better guide. The lean stays on so it keeps being graded.`,
      trailing: true,
    };
  }
  if (v === 'better') {
    return {
      label: "Brain's lean (starting rules, ahead so far)",
      note: `${rules} ${on[0].toUpperCase()}${on.slice(1)}, their odds have been closer to what happened than the market's, by more than luck would explain${brier}. It's an early record and every answer is graded.`,
    };
  }
  if (v === 'about_same') {
    return {
      label: "Brain's lean (starting rules, no better than the market so far)",
      note: `${rules} ${on[0].toUpperCase()}${on.slice(1)}, their odds and the market's have been about even: the gap is within what luck would explain${brier}. Every answer is graded.`,
    };
  }
  return {
    label: "Brain's lean (starting rules, not proven yet)",
    note: n
      ? `${rules} ${on[0].toUpperCase()}${on.slice(1)} it's too early to say whether they beat the market's odds (each closing day counts once; the verdict waits for ${score?.min_days || 5} days, ${days} so far). Every answer is graded.`
      : `${rules} None of its answers are graded yet, so nothing shows they beat the market's odds. Every answer is graded.`,
  };
}

// What the brain's Close Call learning is doing (scorecard.learning, backend yesno.learn): waiting for enough graded
// questions, waiting for the unseen questions to cover enough closing days, tested and not good enough, or live.
// `graded` is the record's count, used when the nightly status hasn't run yet. Returns null with nothing to say.
export function learnText(lr, graded) {
  if (!lr) return null;
  const minG = Number(lr.min_graded || 200);
  const minT = Number(lr.min_t || 1.5);
  const minD = Number(lr.min_days || 5);
  const share = Math.round(Number(lr.test_share || 0.3) * 100);
  const n = Number(lr.graded ?? graded ?? 0);
  const when = lr.at ? new Date(lr.at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'America/New_York' }) : null;
  const t1 = (v) => (v == null ? null : Number(v).toFixed(1));
  const rule = `its odds beat the market's there by more than luck would explain (t of ${minT} or more, each closing day counted once, on at least ${minD} closing days)`;
  const brier = lr.brier_model != null && lr.brier_market != null ? `Brier ${lr.brier_model} vs the market's ${lr.brier_market}` : null;
  const on = lr.test_n ? `${lr.test_n} question${lr.test_n === 1 ? '' : 's'} it never trained on${lr.test_days ? `, closing on ${lr.test_days} day${lr.test_days === 1 ? '' : 's'}` : ''}` : null;
  if (lr.active) {
    return `Learned lean: live${when ? ` (tested ${when})` : ''}. On ${on || 'questions it never trained on'}, its odds beat the market's${brier ? ` (${brier}` : ''}${lr.t != null ? `${brier ? '; ' : ' ('}t ${t1(lr.t)}, each closing day counted once)` : brier ? ')' : ''}. It is re-tested every night and goes back to the starting rules if it stops passing.`;
  }
  if (!lr.test_n) {
    return `Learning comes next: once ${minG} questions are graded (${n.toLocaleString('en-US')} so far), it fits how much each signal should move the market's odds on the older ones and tests that on the newest ${share}%, which it never saw. It replaces the starting rules only if ${rule}.`;
  }
  const head = `Last learning test${when ? ` (${when})` : ''}`;
  if (lr.test_days != null && lr.test_days < minD) {
    return `${head}: the ${lr.test_n} question${lr.test_n === 1 ? '' : 's'} it never trained on close on only ${lr.test_days} day${lr.test_days === 1 ? '' : 's'}, and one market move can settle a whole day's questions, so it waits for ${minD} closing days before judging. Starting rules stay.`;
  }
  const tx = lr.t != null ? `t ${t1(lr.t)}, needs ${minT}${lr.t_days != null ? ' with each closing day counted once' : ''}` : null;
  return `${head}: on ${on}, ${brier ? `its odds scored ${brier}` : 'its odds were no closer to what happened than the market\'s'}${tx ? ` (${tx})` : ''}. Not enough to replace the starting rules; it re-tests every night.`;
}
