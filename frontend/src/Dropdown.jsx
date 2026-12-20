import * as Select from '@radix-ui/react-select'
import { Check, ChevronDown, ChevronsUpDown, Layers3 } from 'lucide-react'

export default function Dropdown({ label, options, value, onChange, name, defaultValue, project }) {
  const items = options.map(option => typeof option === 'string' ? { id: option, label: option } : option)
  return <Select.Root name={name} value={value} onValueChange={onChange}
    defaultValue={value === undefined ? defaultValue || items[0]?.id : undefined} disabled={!items.length}>
    <Select.Trigger className="picker" aria-label={label} title={items.find(o => o.id === value)?.label || label}>
      {project && <span className="project-glyph"><Layers3 size={17}/></span>}
      <span className="picker-text"><Select.Value placeholder={project ? 'No project' : label==='Accessible repositories' ? 'Select a repository' : 'No requirements'}/></span>
      <Select.Icon asChild>{project ? <ChevronsUpDown size={16}/> : <ChevronDown size={16}/>}</Select.Icon>
    </Select.Trigger>
    <Select.Portal>
      <Select.Content className="picker-menu" position="popper" sideOffset={6} collisionPadding={10} align="start">
        <Select.Viewport>
          {items.map(item => <Select.Item className="picker-option" key={item.id} value={item.id}>
            <Select.ItemText>{item.label}</Select.ItemText>
            <Select.ItemIndicator><Check size={16}/></Select.ItemIndicator>
          </Select.Item>)}
        </Select.Viewport>
      </Select.Content>
    </Select.Portal>
  </Select.Root>
}
