/** Sample requests shared by the Today and Inbox previews. */
export const REQUESTS = [
  {
    name: 'Westlife adds a date at 3Arena',
    summary: '2 nights, 8 room rates, up to +28%',
    reason: 'An extra Saturday show increased demand for Friday and Saturday.',
    sources: ['Ticketmaster', '3Arena'],
    revenue: '+€4,920',
    median: '€288 / €361',
    booked: '+11',
    nights: [
      { date: 'Fri 2 Oct', rates: [249, 262, 299, 282], proposed: [319, 335, 383, 362] },
      { date: 'Sat 3 Oct', rates: [329, 345, 379, 397], proposed: [399, 419, 460, 480] },
    ],
  },
  {
    name: 'Ireland v South Africa at Aviva',
    summary: '21 Nov, 4 room rates, +€9 to +€12',
    reason: 'The home rugby fixture lifted demand around the stadium.',
    sources: ['Aviva Stadium'],
    revenue: '+€480',
    median: '€269',
    booked: '+5',
    nights: [{ date: 'Sat 21 Nov', rates: [249, 259, 289, 319], proposed: [258, 269, 300, 331] }],
  },
  {
    name: 'Soft midweek in November',
    summary: '3 nights, lower by €10',
    reason: 'Bookings are coming in more slowly than in the sample comparison period.',
    sources: ['Booking pace'],
    revenue: '−€180',
    median: '€149',
    booked: '0',
    nights: [
      { date: 'Tue 17 Nov', rates: [149], proposed: [139] },
      { date: 'Wed 18 Nov', rates: [149], proposed: [139] },
      { date: 'Thu 19 Nov', rates: [159], proposed: [149] },
    ],
  },
]
