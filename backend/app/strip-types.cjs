// Parser only. Never import, evaluate, or write the submitted module.
const ts = require('typescript')
const source = require('node:fs').readFileSync(0, 'utf8')
const result = ts.transpileModule(source, {
  fileName: 'test.spec.ts',
  reportDiagnostics: true,
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext }
})
if (result.diagnostics.some(issue => issue.category === ts.DiagnosticCategory.Error)) process.exit(1)
process.stdout.write(result.outputText)
