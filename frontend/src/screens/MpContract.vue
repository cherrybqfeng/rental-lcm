<template>
<section v-pre class="screen" id="sc-mp-contract">
  <div class="phone-wrap">
    <div class="phone">
      <div class="notch"><span>9:41</span><span>📶 🔋</span></div>
      <div class="body">
        <div style="text-align:center;font-size:11px;color:#5b6673;margin-bottom:8px">合同详情</div>
        <div style="display:flex;align-items:center;gap:6px">
          <span style="font-size:14px;font-weight:700">合同 202X-041</span>
          <span class="badge b-ok">在租</span>
        </div>
        <div style="font-size:10.5px;color:#5b6673;margin:2px 0 10px">客户A · 3|A|1203</div>
        <div style="display:flex;gap:6px;margin-bottom:12px">
          <div style="flex:1;background:#fff;border:1px solid var(--line);border-radius:8px;padding:8px 10px"><div style="font-size:9.5px;color:#8a96ad">应收</div><div style="font-size:12px;font-weight:700;color:var(--brand-dk)">¥19,614</div></div>
          <div style="flex:1;background:#fff;border:1px solid var(--line);border-radius:8px;padding:8px 10px"><div style="font-size:9.5px;color:#8a96ad">已收</div><div style="font-size:12px;font-weight:700;color:var(--ok)">¥19,614</div></div>
          <div style="flex:1;background:#fff;border:1px solid var(--line);border-radius:8px;padding:8px 10px"><div style="font-size:9.5px;color:#8a96ad">未收</div><div style="font-size:12px;font-weight:700;color:var(--bad)">¥0</div></div>
        </div>
        <div class="mp-h">收款记录</div>
        <div class="mp-card" style="display:flex;justify-content:space-between;align-items:center">
          <div><div style="font-size:11.5px">第 1 期 · 2026-02-05</div><div style="font-size:9.5px;color:#8a96ad">房租 · 核销 2026-02-06</div></div>
          <span style="font-size:11px;color:var(--ok);font-weight:600">已收 ¥19,614.00</span>
        </div>
        <div class="mp-card" style="display:flex;justify-content:space-between;align-items:center">
          <div><div style="font-size:11.5px">第 2 期 · 2026-05-05</div><div style="font-size:9.5px;color:#8a96ad">房租 · 核销 2026-05-06</div></div>
          <span style="font-size:11px;color:var(--ok);font-weight:600">已收 ¥19,614.00</span>
        </div>
        <div class="mp-card" style="display:flex;justify-content:space-between;align-items:center;border-color:var(--warn)">
          <div><div style="font-size:11.5px">第 4 期 · 2026-11-05</div><div style="font-size:9.5px;color:#8a96ad">房租 · 距应付日 14 天（T−10 提醒已发）</div></div>
          <span style="font-size:11px;color:var(--warn);font-weight:700">待付 ¥19,614.00</span>
        </div>
        <div style="background:var(--brand);border-radius:9px;padding:10px 0;text-align:center;color:#fff;font-size:12px;font-weight:700;margin-top:12px">提醒客户付费</div>
        <div style="font-size:9.5px;color:#8a96ad;line-height:1.9;margin-top:10px">
          · 点击「提醒客户付费」→ P6 经企业微信推送付费提醒给客户对接人（留痕可查）<br>
          · 小程序仅查看与提醒，不改业务数据
        </div>
      </div>
      <div class="tabbar">
        <span class="t">首页</span><span class="t on">合同</span><span class="t">我的</span>
      </div>
    </div>
    <div class="anno">
      <b>① 三口径卡片</b><br>应收 / 已收 / 未收，与 Web 台账同源（同一接口）。<br><br>
      <b>② 逐期记录</b><br>期数 / 日期 / 科目 / 状态；待付高亮（琥珀色）。<br><br>
      <b>③ 提醒客户付费</b><br>本期为站内动作（记录留痕）；P6 接企微推送客户，只推事实信息（金额 / 日期 / 期数），不代客户确认任何承诺。<br><br>
      <b>④ 合规</b><br>小程序需企业主体认证 + 服务器域名 ICP 备案 + HTTPS；开发期用测试号 / 体验版。
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>列表 → 详情 → 逐期记录三级导航；「提醒客户付费」生成站内提醒记录（P6 升级为企微推送）；数据与 Web 端一致（同一接口、同一权限判定）。</p>
</section>
</template>
