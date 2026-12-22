module.exports = {
  testDir: '.',
  testMatch: '**/test.spec.ts',
  outputDir: 'results',
  workers: 1,
  retries: Number(process.env.TESTFLOW_RETRIES || 0),
  reporter: [['list'], ['json', { outputFile: 'report.json' }]],
  use: {
    video: process.env.TESTFLOW_PAGE_CAPTURE === '1' ? 'off' : process.env.TESTFLOW_RECORD || 'off',
    trace: process.env.TESTFLOW_RECORD || 'off',
    baseURL: process.env.PLAYWRIGHT_BASE_URL || undefined,
    screenshot: process.env.TESTFLOW_SCREENSHOTS === 'on' ? 'on' : 'only-on-failure',
  },
}
