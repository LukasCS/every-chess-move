  {
    slug: 'every-chess-move',
    row: 25,
    skill: 'Apache Spark',
    name: 'Every Chess Move',
    tagline: 'Every move of a month of online chess, counted by Spark.',
    summary: [
      'Spark reads a monthly games file in the Lichess open-database format, splits it into whole games in parallel, cleans the clock and engine comments away and counts every move: the squares pieces go to, how often the higher-rated player wins against what the Elo formula expects, openings, endings and which piece gives mate.',
      'The report shows every standard rated game played on lichess.org in January 2013: 121,332 games and 8,155,187 moves read in 11.7 s, with every count equal to the one python-chess made while playing the games out.',
    ],
    kinds: ['tool', 'learning'],
    stack: ['Apache Spark 3.5 (PySpark)', 'Python', 'python-chess', 'GitHub Actions'],
    live: { url: 'https://lukascs.github.io/every-chess-move/', label: 'Open the January 2013 report', embed: true },
    checks: ['13 of 13 checks on 2,000 made-up games: unpacking, game and move counts, 8 groups of counts equal to python-chess, the report page filled.', 'Real January 2013 file (121,332 games): 9 of 9 count groups equal to python-chess, 11.7 s on 16 Spark cores.', 'Only one real month read so far.'],
    shots: [
      { file: 'every-chess-move-1', alt: 'Heat map of the destination square of every move played in rated Lichess games in January 2013.' },
    ],
  },
