<template>
<section v-pre class="screen on" id="sc-login">
  <div class="browser" style="max-width:920px;margin:26px auto">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/login</span></div>
    <div style="display:flex;min-height:460px">
      <div style="flex:1;background:linear-gradient(150deg,#2f6bff,#2456c8);color:#fff;padding:44px 38px;display:flex;flex-direction:column;justify-content:center">
        <div style="font-size:20px;font-weight:700">新生丽兰园区</div>
        <div style="font-size:14px;opacity:.85;margin-top:6px">写字楼租赁全生命周期管理系统</div>
        <ul style="font-size:12.5px;line-height:2.1;opacity:.92;padding-left:18px;margin-top:18px">
          <li>合同 — 收款 — 房间 — 客户，一条主线管到底</li>
          <li>每一笔让利可审计 · 每一笔收款可对账</li>
          <li>每一个关键日期有提醒 · 每一次特批可追溯</li>
        </ul>
        <div style="margin-top:auto;font-size:11px;opacity:.7">Rental-LCM · P1–P4 · 部署于 NAS · 数据不出内网</div>
      </div>
      <div style="width:340px;padding:44px 36px;background:#fff">
        <div style="font-size:16px;font-weight:700;margin-bottom:4px">账号登录</div>
        <div style="font-size:12px;color:#8a96ad;margin-bottom:20px">账号由系统管理员创建；首次登录需修改口令</div>
        <div class="fld" style="margin-bottom:14px"><label>账号</label><div class="v">caiwu_zhang</div></div>
        <div class="fld" style="margin-bottom:8px"><label>口令</label><div class="v">••••••••</div></div>
        <div style="font-size:11.5px;color:#8a96ad;margin-bottom:16px">登录失败 5 次将锁定 15 分钟；会话 12 小时有效</div>
        <button class="btn btn-p" style="width:100%;padding:9px">登 录</button>
        <div class="hint" style="margin-top:18px">账号与微信小程序同一套体系；权限按角色（决策人 / 招商 / 财务 / 物业 / 系统管理员）服务端强制。</div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>登录成功按角色渲染菜单与数据范围；首次登录强制改密（≥8 位含字母数字）；登录 / 退出 / 失败均记 <span class="mono">audit_log</span>。P1 期两类身份（普通用户 / 系统管理员），P4 落地五角色 RBAC。</p>
</section>
</template>
