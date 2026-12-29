// 仅供离线预览使用。插件在 Paseo 内直接使用宿主控件。
export function SidebarRow({icon:Icon, label, onPress,trailing}) {
  return <button className="shortcut" onClick={onPress}><Icon size={24}/>{label}<span/>{trailing}</button>;
}
export function SettingsSection({title,children}) {
  return <section><h3>{title}</h3>{children}</section>;
}
export function SettingsCard({children}) { return <div className="card">{children}</div>; }
function Row({label,hint,children}) {
  return <div className="row"><div>{label}<small>{hint}</small></div>{children}</div>;
}
export function SettingsSelect({value,onValueChange,options,...rest}) {
  return <Row {...rest}><select aria-label={rest.label} value={value} onChange={e=>onValueChange(e.target.value)}>
    {options.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select></Row>;
}
export function SettingsSwitch({value,onValueChange,...rest}) {
  return <Row {...rest}><input type="checkbox" checked={value} aria-label={rest.label}
    onChange={e=>onValueChange(e.target.checked)}/></Row>;
}
export function SettingsAction({actionLabel,onPress,...rest}) {
  return <Row {...rest}><button onClick={onPress}>{actionLabel}</button></Row>;
}
