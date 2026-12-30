// Zero to Hero: eight stages mixing piece drills, lessons, puzzle goals and games.
// Drills: one white piece collects every black pawn; pawns never move. `par` = fewest moves.
export const DRILLS = [
  { id: 'd-rook', title: 'The rook', fen: '8/8/p3p3/8/8/8/4p2p/R7 w - - 0 1', par: 4, idea: 'Rooks slide in straight lines: up, down, left, right. As far as the way is clear.' },
  { id: 'd-bishop', title: 'The bishop', fen: '8/8/3p4/8/1p3p2/8/3p4/2B5 w - - 0 1', par: 4, idea: 'Bishops slide diagonally, so a bishop stays on one colour for the whole game.' },
  { id: 'd-queen', title: 'The queen', fen: '8/3p3p/8/8/p7/8/8/3Q4 w - - 0 1', par: 3, idea: 'The queen is a rook and a bishop in one. She is your strongest piece, so keep her safe.' },
  { id: 'd-king', title: 'The king', fen: '8/8/8/5p2/3pp3/8/8/4K3 w - - 0 1', par: 6, idea: 'The king moves one square in any direction. Lose him and you lose the game.' },
  { id: 'd-knight', title: 'The knight', fen: '8/8/8/4p3/2p5/5p2/8/6N1 w - - 0 1', par: 3, idea: 'The knight moves in an L: two squares one way, then one to the side. It is the only piece that jumps over others.' },
  { id: 'd-pawn', title: 'The pawn', fen: '8/8/5p2/4p3/3p4/8/2P5/8 w - - 0 1', par: 4, idea: 'Pawns walk straight ahead, one square, or two on their first move. They capture diagonally, never straight.' },
];
const d = (id) => ({ k: 'drill', id }), l = (id) => ({ k: 'lesson', id }), z = (t, n) => ({ k: 'puzzles', id: `z-${t}-${n}`, t, n }), b = (n) => ({ k: 'beat', id: 'b-' + n, n });
export const STAGES = [
  ['Zero', 'Meet the pieces. No experience needed.', [...DRILLS.map((x) => d(x.id)), l('values')]],
  ['Rookie', 'The rules that decide games.', [l('check'), l('mate'), l('stalemate'), l('castle'), l('promote'), l('enpassant')]],
  ['First wins', 'Finish the job when you are ahead.', [l('backrank'), z('mateIn1', 5), l('ladder'), l('queenmate'), b(1)]],
  ['Solid player', 'Start well and stop giving pieces away.', [l('principles'), l('scholars'), z('hangingPiece', 5), b(2)]],
  ['Tactician', 'Win material by force.', [l('fork'), l('pin'), l('skewer'), l('discovered'), l('defender'), z('fork', 10), b(3)]],
  ['Finisher', 'Turn small edges into full points.', [l('seventh'), l('rookmate'), l('opposition'), l('holddraw'), l('square'), z('pawnEndgame', 8), b(4)]],
  ['Attacker', 'Openings of your own and real attacks.', [l('london'), l('caro'), l('qgd'), l('gambit'), l('smothered'), l('greek'), z('mateIn2', 10), b(5)]],
  ['Hero', 'Endings the strong players know, and the hardest opponents.', [l('breakthrough'), l('lucena'), l('philidor'), { k: 'rating', id: 'r-1600', n: 1600 }, b(6), b(7)]],
];
