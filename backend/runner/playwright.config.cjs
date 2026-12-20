module.exports = {
  testDir: '.',
  testMatch: '**/test.spec.ts',
  outputDir: 'results',
  workers: 1,
  reporter: [['list'], ['json', { outputFile: 'report.json' }]],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || undefined,
    screenshot: process.env.TESTFLOW_SCREENSHOTS === 'on' ? 'on' : 'only-on-failure',
  },
}
