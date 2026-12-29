import { useSyncExternalStore } from "react";
import { Image, Text, View } from "react-native";
import type { PluginIconProps, PluginSidebarItemProps, PluginSurfaceProps } from "@getpaseo/plugin/client";
import { SettingsAction, SettingsCard, SettingsSection, SettingsSelect, SettingsSwitch, SidebarRow } from "@getpaseo/plugin/client/ui";
import { art } from "./art";
import { themes, activeTheme } from "./palettes";
import { change, defaults, snapshot, subscribe, type Options } from "./web";

export function Avatar({size}: PluginIconProps) {
  return <Image source={{uri: art.icon}} resizeMode="cover" style={{width:size, height:size, borderRadius:size * 0.3}}/>;
}

export function Shortcut({theme, open}: Pick<PluginSidebarItemProps, "theme"> & {open: () => void}) {
  const options = useSyncExternalStore(subscribe, snapshot);
  const active = activeTheme(theme);
  if (!options.shortcut || !active) return null;
  return <SidebarRow icon={Avatar} label={active.name} onPress={open}
    trailing={<Text style={{color:theme.colors.accent, fontSize:theme.fontSize?.sm ?? 12}}>›</Text>}/>;
}

const choices = [
  {value:"full", label:"原画"},
  {value:"soft", label:"柔和"},
  {value:"off", label:"纯色"},
] as const;

export function Settings({theme,layout}: PluginSurfaceProps) {
  const {colors:c, fontSize:font} = theme;
  const options = useSyncExternalStore(subscribe,snapshot);
  const active = activeTheme(theme);
  const web = layout.platform === "web";
  return (
    <View style={{gap:layout.compact ? 16 : 24}}>
      <View style={{gap:12}}>
        <View style={{flexDirection:"row", gap:12}}>
          {themes.map(item => {
            const selected = active?.id === item.id;
            return (
              <View key={item.id} style={{flex:1, gap:8}}>
                <View style={{borderRadius:14, overflow:"hidden", borderWidth:1,
                  borderColor:selected ? c.accent : c.border, backgroundColor:c.surface1}}>
                  <Image source={{uri:art[item.id]}} resizeMode="cover"
                    style={{width:"100%", aspectRatio:1.5}} accessibilityLabel={item.name}/>
                </View>
                <Text style={{fontSize:font?.base ?? 14, fontWeight:"600", color:selected ? c.accent : c.foreground}}>
                  {item.name}{selected ? "  ✓" : ""}
                </Text>
              </View>
            );
          })}
        </View>
        <Text style={{fontSize:font?.base ?? 14, lineHeight:(font?.base ?? 14)*1.55, color:c.foregroundMuted}}>
          {active ? "在「设置 → 外观」里切换主题。选回原主题即可收起小零。" : "请到「设置 → 外观」选择上方任一主题，小零就会出现。"}
        </Text>
      </View>
      {web ? <>
        <SettingsSection title="画面">
          <SettingsCard>
            <SettingsSelect<Options["artwork"]> label="背景插画" hint="聊天正文下方会自动淡化，小窗口也能看清文字。"
              options={choices} value={options.artwork} onValueChange={artwork => change({artwork})}/>
            <SettingsSwitch label="探头小零" hint="让小零趴在输入框上。小窗口和全屏编辑时自动隐藏。"
              value={options.peek} onValueChange={peek => change({peek})}/>
            <SettingsSwitch label="薄荷工具栏图标" hint="替换搜索、新建、设置等常用按钮的图案。"
              value={options.icons} onValueChange={icons => change({icons})}/>
            <SettingsSwitch label="侧栏快捷入口" hint="点击侧栏的小零头像即可回到这里。"
              value={options.shortcut} onValueChange={shortcut => change({shortcut})}/>
          </SettingsCard>
        </SettingsSection>
        <SettingsSection title="本机偏好">
          <SettingsCard>
            <SettingsAction label="恢复默认效果" hint="只会重置上面的四项偏好，保留已选主题。"
              actionLabel="恢复默认" onPress={() => change(defaults)}/>
          </SettingsCard>
        </SettingsSection>
      </> : <Text style={{color:c.foregroundMuted,fontSize:font?.base ?? 14}}>
        此设备使用原生配色。背景插画、输入框贴纸和工具栏图标可在桌面版中设置。
      </Text>}
    </View>
  );
}
