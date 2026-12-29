import {createRoot} from "react-dom/client";
import {useState} from "react";
import contribute from "../index.client";
import {snapshot} from "../client/web";

const themes=[];
let Settings,Entry,command,openPage;
const host={
  addTheme(t){themes.push(t)},
  addSettingsScreen(item){Settings=item.Component},
  addSidebarFooterItem(item){Entry=item.Component},
  addCommandCenterItem(item){ command=item },
  openSettings(id){if (id==="appearance") openPage(true)}
};
const stop=contribute(host);
const fallback={...themes[0],id:"default",name:"默认深色",colors:{...themes[0].colors,
  background:"#191b1b", sidebar:"#151717",raised:"#222424",control:"#292b2b",
  accent:"#edf2ef",ring:"#697671",surface3:"#404543",sidebarSelected:"#373939",border:"#343736"}};

const paths={
  "menu-button":"M3 4h18v16H3z M9 4v16","sidebar-search":"M18 10A7 7 0 1 1 4 10a7 7 0 1 1 14 0M16 16l5 5",
  "sidebar-schedules":"M4 5h16v16H4zM4 10h16M8 3v4M16 3v4",
  "sidebar-archived":"M2 4h20v4H2zM4 8v12h16V8M10 12h4",
  "sidebar-add-project":"M3 5h6l2 2h10v13H3zM12 11v6M9 14h6",
  "sidebar-help":"M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0M9 9a3 3 0 1 1 4 3l-1 2M12 17v.5",
  "sidebar-settings":"M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0M16 12a4 4 0 1 1-8 0a4 4 0 1 1 8 0",
  "sidebar-hosts-trigger":"M3 4h18v12H3zM7 20h10M12 16v4",
  chat:"M3 4h18v13H9l-6 4z",folder:"M3 5h6l2 2h10v13H3z",
};
function Glyph({id}) {
  return <span data-testid={id} className="glyph"><svg width="17" height="17" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    <path d={paths[id]??"M12 4v16M4 12h16"}/></svg></span>;
}
function Sidebar({theme}){
  return <aside>
    <div className="tools"><Glyph id="menu-button"/><i/><Glyph id="sidebar-search"/><Glyph id="sidebar-global-new-workspace"/></div>
    <section className="projects" data-testid="sidebar-nav-scroll">
      {[
        ["星轨工作室","修复窗口缩放","主题预览","整理资源目录"],
        ["paseo","侧栏状态提示","优化文件搜索"],
        ["小零 · 零点调频","夜班列车","落日站台"],
        ["tools"],["docs"],["examples"]
      ].map(([name,...rows],idx)=><div key={name} className="group">
        <div className="project"><Glyph id="folder"/>{name}<i/>{rows.length?"⌄":"›"}</div>
        {rows.map((label,j)=><div key={label} data-testid={"sidebar-workspace-row-"+idx+j} aria-selected={!idx&&!j} className="session">
          <Glyph id="chat"/>{label}<i/><small>{j+2} 时</small></div>)}
      </div>)}
    </section>
    <div data-testid="sidebar-footer">
      <Entry theme={theme}/>
      <div className="tools" data-testid="sidebar-footer-bottom-line">
        <Glyph id="sidebar-add-project"/><Glyph id="sidebar-hosts-trigger"/><Glyph id="sidebar-schedules"/>
        <Glyph id="sidebar-archived"/><i/><Glyph id="sidebar-help"/><button aria-label="打开主题设置" onClick={()=>openPage(true)}><Glyph id="sidebar-settings"/></button>
      </div>
    </div>
  </aside>;
}
function Chat(){
  return <>
    <div data-testid="workspace-tabs-row" className="tabs">
      <span aria-selected="true" data-testid="workspace-tab-agent_sample">修复窗口缩放　×</span>
      <span>主题预览</span><Glyph id="workspace-new-tab-button"/>
    </div>
    <div className="chatbox"><div data-testid="agent-chat-scroll">
      <div className="messages">
        <div data-testid="user-message">窗口缩放后，画布上的文字有点糊。帮我看看。</div>
        <article data-testid="assistant-message">
          <p>找到原因了。切换显示器后，画布还在用上一块屏幕的像素比例。</p>
          <p>我把尺寸更新放进了同一个函数，窗口变化时会重新读取当前屏幕的比例。</p>
          <div className="code"><div>TypeScript　　 window.ts</div>
            <pre><b>function</b> <em>resizeCanvas</em>(width, height) {"{"}<br/>
              {"  "}<b>const</b> ratio = window.devicePixelRatio || 1;<br/>
              {"  "}renderer.<em>setPixelRatio</em>(ratio);<br/>
              {"  "}renderer.<em>setSize</em>(width, height);<br/>{"}"}</pre>
          </div>
          <div className="record">›　已编辑 1 个文件<i/><strong>+ 9</strong>　− 3</div>
          <p>切换到 150% 缩放后，文字和图标都保持清晰。</p>
          <small>✓　已完成　　　 22:48　　　·　　　工作了 1 分 12 秒</small>
        </article>
      </div>
    </div></div>
    <div className="compose"><div data-testid="message-input-root"><div><div>
      <div className="field"><div data-composer-input="" contentEditable suppressContentEditableWarning data-placeholder="给智能体发消息，或输入 / 选择命令"></div>
        <div data-testid="agent-controls-toolbar"><Glyph id="message-input-attach-button"/>自动选择 ﹀　　 项目权限 ﹀<i/><span>↑</span></div>
      </div>
    </div></div></div></div>
  </>;
}
function App(){
  const [id,select]=useState("night");
  const [settings,show]=useState(false);
  openPage=show;
  const list=[...themes,fallback];
  const active=list.find(t=>t.id===id);
  const c=active.colors;
  const root=document.documentElement;
  root.className=id==="default" ? "dark" : active.appearance==="dark" ? "pluginDark" : "pluginLight";
  Object.entries(c).forEach(([k,v])=>root.style.setProperty("--"+k,v));
  root.style.setProperty("--colors-ring",c.ring);
  root.style.setProperty("--colors-accent",c.accent);
  const theme={colors:{...c,surface0:c.background,surface1:c.raised,foregroundMuted:c.mutedForeground}};
  return <><Sidebar theme={theme}/><main>
    <header><span>星轨工作室</span><small>离线预览</small><i/>
      <select value={id} aria-label="预览主题" onChange={e=>select(e.target.value)}>
        {list.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}
      </select>
      <button onClick={()=>settings?show(false):command.onSelect(host)}>{settings?"返回会话":"主题设置"}</button>
    </header>
    {settings?<div data-testid="settings-detail-scroll-body"><div className="settings">
      <h2>小零 · 零点调频</h2><Settings theme={theme} layout={{platform:"web",compact:innerWidth<800}}/>
    </div></div>:<Chat/>}
  </main></>;
}
createRoot(document.getElementById("demo")).render(<App/>);
window.preview={stop,snapshot,themes};
