import {
  Layers, LayoutDashboard, Files, ListChecks, CodeXml, PlayCircle, ChartNoAxesColumn,
  Sparkles, Settings2, GitBranch, ChevronRight, Activity
} from 'lucide-react'

const icons = {
  Overview: LayoutDashboard, Requirements: Files, 'Test cases': ListChecks,
  'Test suites': Layers, Automation: CodeXml, Executions: PlayCircle, Reports: ChartNoAxesColumn,
  'AI settings': Settings2, 'AI assistant': Sparkles, Repositories: GitBranch,

}

export function Glyph({ name, size = 19 }) {
  const Icon = icons[name] || Activity
  return <Icon size={size} strokeWidth={1.8} aria-hidden="true" />
}

export function Logo() {
  return <span className="wordmark"><img src="/flow.svg" alt="" width="37" height="37" /><span>testflow</span></span>
}


export function DisclosureIcon() {
  return <span className="disclosure-icon" aria-hidden="true"><ChevronRight size={19} strokeWidth={2}/></span>
}
