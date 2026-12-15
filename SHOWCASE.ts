  {
    slug: 'every-chess-move',
    row: 25,
    skill: 'Apache Spark',
    name: 'Every Chess Move',
    tagline: 'Every move of a month of online chess, counted by Spark.',
    summary: [
      'Spark reads a monthly games file in the Lichess open-database format, splits it into whole games in parallel, cleans the clock and engine comments away and counts every move: the squares pieces go to, how often the higher-rated player wins against what the Elo formula expects, openings, endings and which piece gives mate.',
      'So far it has only been tested on made-up games in the same format, because the Lichess site could not be reached where it was built: 20,000 games and 1,396,888 moves read in 12.3 s, with every count equal to the one python-chess made while playing the games out.',
    ],
    kinds: ['tool', 'learning'],
    stack: ['Apache Spark 3.5 (PySpark)', 'Python', 'python-chess', 'GitHub Actions'],
    live: { url: 'https://lukascs.github.io/every-chess-move/', label: 'Open the report (made-up sample)', embed: true },
    checks: ['13 of 13 checks on 2,000 made-up games: unpacking, game and move counts, 8 groups of counts equal to python-chess, the report page filled.', '20,000-game sample: 8 of 8 count groups equal to python-chess, 12.3 s on 4 cores.', 'Not yet run on a real Lichess file.'],
    shots: [
      { file: 'every-chess-move-1', alt: 'Heat map of the destination square of every move in the 20,000 made-up sample games.' },
    ],
  },
