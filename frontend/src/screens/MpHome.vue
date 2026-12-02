<template>
<section v-pre class="screen" id="sc-mp-home">
  <div class="phone-wrap">
    <div class="phone">
      <div class="notch"><span>9:41</span><span>📶 🔋</span></div>
      <div class="body">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
          <span style="font-size:12px;font-weight:700">租赁管理 ▾</span><span style="font-size:10px;color:#8a96ad">V1.0</span>
        </div>
        <div style="background:var(--brand);border-radius:10px;padding:12px 14px;color:#fff;margin-bottom:12px">
          <div style="font-size:13px;font-weight:700">早上好，王财务</div>
          <div style="font-size:10.5px;opacity:.85;margin-top:2px">本月应收 ¥212,400 · 未收 ¥21,452</div>
        </div>
        <div class="mp-h">待办提醒（3）</div>
        <div class="mp-card">
          <div style="display:flex;gap:6px;align-items:center"><span class="badge b-bad">逾期 30 日</span><span style="margin-left:auto;font-size:10px;color:#8a96ad">10-22</span></div>
          <div style="font-size:11.5px;margin-top:5px">客户C ¥15,200.00 → M3 催收</div>
        </div>
        <div class="mp-card">
          <div style="display:flex;gap:6px;align-items:center"><span class="badge b-warn">到期 T−90</span><span style="margin-left:auto;font-size:10px;color:#8a96ad">10-21</span></div>
          <div style="font-size:11.5px;margin-top:5px">客户B 2027-01-14 到期 → 启动续租沟通</div>
        </div>
        <div class="mp-card">
          <div style="display:flex;gap:6px;align-items:center"><span class="badge b-info">递增 T−30</span><span style="margin-left:auto;font-size:10px;color:#8a96ad">10-20</span></div>
          <div style="font-size:11.5px;margin-top:5px">3 份合同 11 月涨租 5% → 核对收款计划</div>
        </div>
        <div class="mp-h">快捷入口</div>
        <div style="display:flex;gap:8px;margin-bottom:12px">
          <div style="flex:1;background:var(--brand-bg);border-radius:9px;padding:10px 0;text-align:center;font-size:10.5px;color:var(--brand-dk)">合同</div>
          <div style="flex:1;background:var(--ok-bg);border-radius:9px;padding:10px 0;text-align:center;font-size:10.5px;color:#0d7a41">收款</div>
          <div style="flex:1;background:var(--warn-bg);border-radius:9px;padding:10px 0;text-align:center;font-size:10.5px;color:#9c6410">房源</div>
          <div style="flex:1;background:var(--purple-bg);border-radius:9px;padding:10px 0;text-align:center;font-size:10.5px;color:var(--purple)">佣金</div>
        </div>
        <div class="mp-h">经营摘要</div>
        <div class="mp-card" style="font-size:10.5px;color:#5b6673;line-height:2">
          在租合同 17 ｜ 在租面积 16,587 ㎡<br>出租率 68.4% ｜ 退租中 3<br>本月应收 ¥212,400 · 未收 ¥21,452
        </div>
      </div>
      <div class="tabbar">
        <span class="t on">首页</span><span class="t">合同</span><span class="t">我的</span>
      </div>
    </div>
    <div class="anno">
      <b>① 待办与提醒</b><br>与 Web 消息中心同源，12 类规则生成的提醒按角色推送；点击跳转对应合同 / 客户。<br><br>
      <b>② 经营摘要</b><br>决策人视角：在租 / 面积 / 出租率 / 应收。<br><br>
      <b>③ 快捷入口</b><br>按角色显示可见模块（财务侧重收款 / 对账）。<br><br>
      <b>④ 底部 Tab</b><br>首页 / 合同 / 我的；订阅消息服务通知可达。账号与 Web 端同一体系，权限一致。
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>账号绑定登录后按同一 RBAC 渲染；待办点击跳详情；订阅消息（服务通知）触达待办与逾期提醒，用户取消订阅后回落站内；小程序仅查看与提醒，不改业务数据。</p>
</section>
</template>
